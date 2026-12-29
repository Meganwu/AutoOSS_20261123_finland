import json
from datetime import datetime
from pathlib import Path

from AutoOSS.img_modules.img_attrib_old import mol_property
from AutoOSS.utils.extract_img_from_sxm import numpy_f4_to_grayscale
import cv2
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Ellipse
from scipy import ndimage as ndi
from scipy.spatial.distance import cdist
from skimage import filters, measure

# from .blob_detector import create_blob_detector, pad_self_reflect, detect_blobs_on_padded_self


class img_global_property:

    def __init__(self, img, scan_center_x=0, scan_center_y=0, scan_size_w=None, scan_size_h=None, scan_angle=0) -> None:
        '''Img format: img=cv2.imread(img_path); img = cv2.cvtColor(img_large, cv2.COLOR_BGR2GRAY)'''

        # numpy shape is (rows, cols) = (y, x)
        self.scan_pixels_y, self.scan_pixels_x = img.shape[:2]

        if scan_size_w is None:
            scan_size_w = self.scan_pixels_x
        if scan_size_h is None:
            scan_size_h = self.scan_pixels_y

        self.scan_center_x = scan_center_x
        self.scan_center_y = scan_center_y
        self.scan_size_w = scan_size_w
        self.scan_size_h = scan_size_h
        self.scan_angle = scan_angle
        self.scan_unit_x = self.scan_size_w / self.scan_pixels_x
        self.scan_unit_y = self.scan_size_h / self.scan_pixels_y
        self.scan_bound = [self.scan_center_x - self.scan_size_w / 2, self.scan_center_x + self.scan_size_w / 2,
                           self.scan_center_y - self.scan_size_h / 2, self.scan_center_y + self.scan_size_h / 2]
        self.img_raw = img*1e9  # convert to nm scale for terrace height analysis
        self.img_gray = numpy_f4_to_grayscale(img)
        # Grayscale floats in [0, 1], used by the quality metrics below.
        self.img_norm = self.normalize(img)
        self.img_plane_corrected = self.remove_plane(img=self.img_raw)
        self.img_plane_corrected_gray = numpy_f4_to_grayscale(self.img_plane_corrected)

    @staticmethod
    def normalize(img):
        """Convert a grayscale (or BGR) image to float64 in [0, 1]."""
        img = np.asarray(img)
        if img.ndim == 3:
            img = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2GRAY)
        if np.issubdtype(img.dtype, np.integer):
            return img.astype(np.float64) / np.iinfo(img.dtype).max
        img = img.astype(np.float64)
        finite = np.isfinite(img)
        if np.any(finite):
            finite_values = img[finite]
            value_min = finite_values.min()
            value_max = finite_values.max()
            if value_max > 1.0 or value_min < 0.0 or value_max < 1e-3:   # < 1e-3: raw heights in m
                img = img.copy()
                img[finite] = (
                    (finite_values - value_min)
                    / max(value_max - value_min, 1e-12)
                )
        return img

    @staticmethod
    def to_python(metrics):
        """Turn numpy scalars (np.float64, np.int64, ...) into plain float/int."""
        return {k: v.item() if isinstance(v, np.generic) else v
                for k, v in metrics.items()}

    @staticmethod
    def robust_std(values):
        """Standard deviation estimated from the median absolute deviation."""
        return 1.4826 * np.median(np.abs(values - np.median(values)))

    def remove_plane(self, img=None):
        """Remove a best-fit plane before computing texture metrics."""
        if img is None:
            img = self.img_norm
        y, x = np.indices(img.shape)
        valid = np.isfinite(img)
        if not np.any(valid):
            return np.full_like(img, np.nan)
        design = np.column_stack(
            (x[valid].ravel(), y[valid].ravel(),
             np.ones(np.count_nonzero(valid)))
        )
        coefficients, *_ = np.linalg.lstsq(design, img[valid].ravel(), rcond=None)
        fitted = np.full(img.shape, np.nan, dtype=np.float64)
        fitted[valid] = design @ coefficients
        residual = np.full(img.shape, np.nan, dtype=np.float64)
        residual[valid] = img[valid] - fitted[valid]
        
        return residual

    def remove_tilt(self, img, terrace_labels, max_iter=20):
        """
        Remove the sample tilt, but keep the steps between terraces.

        All terraces share one tilt and each has its own height:
            z = a*x + b*y + height of the terrace
        so a and b come only from the slopes inside the terraces. Molecules
        and other outliers get less weight in every iteration.
        Without terraces, a plane is removed from the whole image.
        """
        rows, cols = np.nonzero((terrace_labels > 0) & np.isfinite(img))
        if rows.size == 0:
            return self.remove_plane(img=img)
        terrace = terrace_labels[rows, cols]
        z = np.asarray(img, dtype=np.float64)[rows, cols]
        weights = np.ones(z.size)

        def center(values):
            # subtract the weighted mean of its terrace from each pixel
            total = np.maximum(np.bincount(terrace, weights), 1e-12)
            return values - (np.bincount(terrace, weights * values) / total)[terrace]

        tilt = np.zeros(2)
        for _ in range(max_iter):
            xy, dz = np.column_stack((center(cols), center(rows))), center(z)
            new_tilt = np.linalg.lstsq(xy.T @ (weights[:, None] * xy),
                                       xy.T @ (weights * dz), rcond=None)[0]
            residual = dz - xy @ new_tilt
            limit = 4.7 * max(self.robust_std(residual), 1e-3 * np.std(dz), 1e-12)
            weights = np.clip(1 - (residual / limit) ** 2, 0, None) ** 2
            done = np.allclose(new_tilt, tilt, rtol=1e-4, atol=1e-9)
            tilt = new_tilt
            if done:
                break

        self.tilt = tilt      # slope in x (columns) and y (rows), img unit per pixel
        yy, xx = np.indices(img.shape)
        corrected = img - tilt[0] * xx - tilt[1] * yy
        return corrected - np.nanmean(corrected)

    def spot_metrics(self, min_area, max_area):
        """
        Estimate bright-spot count and size using an Otsu threshold.

        This simple detector may include large boundaries or miss dim spots.
        """
        img = self.img_norm
        finite = np.isfinite(img)
        finite_values = img[finite]
        if finite_values.size == 0:
            return self.to_python({
                "spot_threshold": np.nan,
                "spot_count": 0,
                "spot_density_per_10000_px": 0.0,
                "spot_mean_area_px": np.nan,
            })
        threshold = filters.threshold_otsu(finite_values)
        mask = finite & (img > threshold)
        labels = measure.label(mask, connectivity=2)

        areas = [
            region.area
            for region in measure.regionprops(labels)
            if min_area <= region.area <= max_area
        ]

        return self.to_python({
            "spot_threshold": threshold,
            "spot_count": len(areas),
            "spot_density_per_10000_px": len(areas) * 10000 / finite_values.size,
            "spot_mean_area_px": np.mean(areas) if areas else np.nan,
        })

    def streak_terrace_metrics(self, streak_rows=5, streak_k=4.0,
                               edge_sigma=3.0, min_terrace_area=500):
        """
        Separate scan streaks from terrace steps.

        Streaks are thin and lie along the fast-scan (row) direction, so a
        median filter `streak_rows` tall and 1 px wide removes them while
        keeping step edges of any shape. Raise `streak_rows` for wide
        bands of noisy lines.

        Returns (metrics, maps); maps holds the masks for plotting.
        """
        img = self.img_norm
        valid_pixels = np.isfinite(img)
        if not np.any(valid_pixels):
            empty_labels = np.zeros_like(img, dtype=int)
            empty_metrics = {
                "streak_fraction": np.nan,
                "streak_row_count": 0,
                "streak_amplitude": np.nan,
                "step_edge_density": np.nan,
                "terrace_count": 0,
                "terrace_mean_area_px": np.nan,
                "terrace_areas_px": [],
                "terrace_areas_nm2": [],
                "terrace_centers_px": [],
                "terrace_centers_nm": [],
                "terrace_mean_area_nm2": np.nan,
                "terrace_mean_height": np.nan,
                "terrace_heights": [],
                "terrace_heights_raw": [],
                "terrace_heights_plane_corrected": [],
                "terrace_mean_height_plane_corrected": np.nan,
                "terrace_largest_area_nm2": np.nan,
                "terrace_largest_fraction": np.nan,
                "terrace_roughness": np.nan,
            }
            empty_maps = {
                "destreaked": img,
                "streak_mask": np.zeros_like(img, dtype=bool),
                "edge_mask": np.zeros_like(img, dtype=bool),
                "terrace_labels": empty_labels,
                "terrace_areas_px": np.empty(0, dtype=float),
                "terrace_areas_nm2": np.empty(0, dtype=float),
                "terrace_areas_fraction": np.empty(0, dtype=float),
                "terrace_heights": np.empty(0, dtype=float),
                "terrace_heights_plane_corrected": np.empty(0, dtype=float),
                "terrace_centers_px": np.empty((0, 2), dtype=float),
                "terrace_centers_nm": np.empty((0, 2), dtype=float),
            }
            self.destreaked = img
            self.streak_mask = empty_maps["streak_mask"]
            self.edge_mask = empty_maps["edge_mask"]
            self.terrace_labels = empty_labels
            self.terrace_areas_px = empty_maps["terrace_areas_px"]
            self.terrace_areas_nm2 = empty_maps["terrace_areas_nm2"]
            self.terrace_areas_fraction = empty_maps["terrace_areas_fraction"]
            self.terrace_heights = empty_maps["terrace_heights"]
            self.terrace_heights_plane_corrected = (
                empty_maps["terrace_heights_plane_corrected"]
            )
            self.terrace_centers_px = empty_maps["terrace_centers_px"]
            self.terrace_centers_nm = empty_maps["terrace_centers_nm"]
            return self.to_python(empty_metrics), empty_maps

        fill_value = np.nanmedian(img[valid_pixels])
        processing_img = np.where(valid_pixels, img, fill_value)

        # 1. Streaks: what the vertical median filter removes.
        destreaked = ndi.median_filter(processing_img, size=(streak_rows, 1))
        streak_residual = processing_img - destreaked
        streak_residual = np.where(valid_pixels, streak_residual, 0.0)
        # Screenshots are often upscaled (duplicated rows/cols), which makes
        # most residuals exactly 0; estimate noise from the non-zero ones.
        nonzero = streak_residual[streak_residual != 0]
        noise = max(self.robust_std(nonzero) if nonzero.size else 0.0, 1e-6)
        streak_mask = np.abs(streak_residual) > streak_k * noise
        streak_row_fraction = streak_mask.mean(axis=1)

        # 2. Step edges: strong gradients in the de-streaked image.
        gy, gx = np.gradient(ndi.gaussian_filter(destreaked, edge_sigma))
        gradient = np.hypot(gx, gy)
        gradient_values = gradient[valid_pixels]
        edge_threshold = max(filters.threshold_otsu(gradient_values),
                             3 * np.median(gradient_values))
        edge_mask = valid_pixels & (gradient > edge_threshold)

        # 3. Terraces: large flat regions between the edges.
        #    Roughness = robust RMS after fitting a plane to each terrace,
        #    so step heights and adsorbates barely affect it.
        labels = measure.label(valid_pixels & ~edge_mask, connectivity=1)
        terrace_labels = np.zeros_like(labels)
        areas, roughness, heights, heights_plane_corrected, centers_px = [], [], [], [], []

        for region in measure.regionprops(labels):
            if region.area < min_terrace_area:
                continue
            rows, cols = region.coords.T
            z = destreaked[rows, cols]
            design = np.column_stack((cols, rows, np.ones(z.size)))
            coefficients, *_ = np.linalg.lstsq(design, z, rcond=None)
            roughness.append(self.robust_std(z - design @ coefficients))
            raw_z = np.asarray(self.img_raw)[rows, cols].astype(np.float64)
            raw_z = raw_z[np.isfinite(raw_z)]
            heights.append(float(np.mean(raw_z)) if raw_z.size else np.nan)
            areas.append(region.area)
            center_row, center_col = region.centroid
            centers_px.append([center_col, center_row])
            terrace_labels[rows, cols] = len(areas)

        # 4. Heights without the sample tilt: one tilt for all terraces, so the
        #    steps stay. Median: molecules on a terrace barely change its height.
        self.img_plane_corrected = self.remove_tilt(self.img_raw, terrace_labels)
        self.img_plane_corrected_gray = numpy_f4_to_grayscale(self.img_plane_corrected)
        for label in range(1, len(areas) + 1):
            corrected_z = self.img_plane_corrected[terrace_labels == label]
            corrected_z = corrected_z[np.isfinite(corrected_z)]
            heights_plane_corrected.append(
                float(np.median(corrected_z)) if corrected_z.size else np.nan
            )

        areas = np.asarray(areas, dtype=float)
        heights = np.asarray(heights, dtype=float)
        heights_plane_corrected = np.asarray(
            heights_plane_corrected, dtype=float
        )
        centers_px = np.asarray(centers_px, dtype=float).reshape((-1, 2))
        pixel_area = self.scan_unit_x * self.scan_unit_y
        terrace_areas_nm2 = areas * pixel_area
        terrace_areas_fraction = areas / img.size
        terrace_centers_nm = (
            np.column_stack((
                centers_px[:, 0] * self.scan_unit_x + self.scan_bound[0],
                self.scan_bound[3] - centers_px[:, 1] * self.scan_unit_y,
            ))
            if centers_px.size
            else np.empty((0, 2), dtype=float)
        )
        has_terraces = areas.size > 0
        terrace_destreaked = np.where(valid_pixels, destreaked, np.nan)

        metrics = {
            "streak_fraction": streak_mask[valid_pixels].mean(),
            "streak_row_count": int(np.sum(streak_row_fraction > 0.2)),
            "streak_amplitude": np.sqrt(
                np.mean(streak_residual[valid_pixels] ** 2)
            ),
            "step_edge_density": edge_mask[valid_pixels].mean(),
            "terrace_count": int(areas.size),
            "terrace_mean_area_px": areas.mean() if has_terraces else np.nan,
            "terrace_areas_px": areas.tolist() if has_terraces else [],
            "terrace_areas_nm2": terrace_areas_nm2.tolist() if has_terraces else [],
            "terrace_areas_fraction": terrace_areas_fraction.tolist() if has_terraces else [],
            "terrace_heights": heights.tolist() if has_terraces else [],
            "terrace_heights_raw": heights.tolist() if has_terraces else [],
            "terrace_heights_plane_corrected": (
                heights_plane_corrected.tolist() if has_terraces else []
            ),
            "terrace_mean_height": (
                float(np.nanmean(heights)) if has_terraces else np.nan
            ),
            "terrace_mean_height_plane_corrected": (
                float(np.nanmean(heights_plane_corrected))
                if has_terraces else np.nan
            ),
            "terrace_centers_px": (
                centers_px.tolist() if has_terraces else []
            ),
            "terrace_centers_nm": (
                terrace_centers_nm.tolist() if has_terraces else []
            ),
            "terrace_mean_area_nm2": (
                terrace_areas_nm2.mean() if has_terraces else np.nan
            ),
            "terrace_largest_area_nm2": (
                terrace_areas_nm2.max() if has_terraces else np.nan
            ),
            "terrace_largest_fraction": (
                areas.max() / np.count_nonzero(valid_pixels)
                if has_terraces else np.nan
            ),
            "terrace_roughness": (
                np.average(roughness, weights=areas) if has_terraces else np.nan
            ),
        }
        maps = {
            "destreaked": terrace_destreaked,
            "streak_mask": streak_mask,
            "edge_mask": edge_mask,
            "terrace_labels": terrace_labels,
            "terrace_areas_px": areas,
            "terrace_areas_nm2": terrace_areas_nm2,
            "terrace_areas_fraction": terrace_areas_fraction,
            "terrace_heights": heights,
            "terrace_heights_raw": heights,
            "terrace_heights_plane_corrected": heights_plane_corrected,
            "terrace_centers_px": centers_px,
            "terrace_centers_nm": terrace_centers_nm,
        }
        self.destreaked = terrace_destreaked
        self.streak_mask = streak_mask
        self.edge_mask = edge_mask
        self.terrace_labels = terrace_labels
        self.terrace_areas_px = areas
        self.terrace_areas_nm2 = terrace_areas_nm2
        self.terrace_areas_fraction = terrace_areas_fraction
        self.terrace_heights = heights
        self.terrace_heights_raw = heights
        self.terrace_heights_plane_corrected = heights_plane_corrected
        self.terrace_centers_px = centers_px
        self.terrace_centers_nm = terrace_centers_nm
        return self.to_python(metrics), maps

    def analyze(self, min_area=10, max_area=1000, streak_rows=5, min_terrace_area=500):
        img = self.img_norm
        finite = np.isfinite(img)
        residual = self.remove_plane()
        residual_valid = residual[finite]
        residual_mean = np.mean(residual_valid) if residual_valid.size else np.nan
        centered = residual - residual_mean

        # Sa and Sq are computed after removing a best-fit plane.
        centered_valid = centered[finite]
        sa = np.mean(np.abs(centered_valid)) if centered_valid.size else np.nan
        sq = np.sqrt(np.mean(centered_valid ** 2)) if centered_valid.size else np.nan

        # High-frequency residual: a noise/texture proxy, not pure noise.
        finite_values = img[finite]
        if finite_values.size:
            fill_value = np.mean(finite_values)
            processing_img = np.where(finite, img, fill_value)
        else:
            processing_img = np.zeros_like(img)
        high_frequency = processing_img - ndi.gaussian_filter(processing_img, sigma=1)
        high_frequency = high_frequency[finite]

        # Row/column mean variation, relative to total detrended variation.
        # Large objects can also increase these scores: inspect the ROI.
        eps = 1e-12
        row_means = np.array([
            np.mean(centered[row, finite[row]])
            if np.any(finite[row]) else np.nan
            for row in range(centered.shape[0])
        ])
        col_means = np.array([
            np.mean(centered[finite[:, col], col])
            if np.any(finite[:, col]) else np.nan
            for col in range(centered.shape[1])
        ])
        row_means = row_means[np.isfinite(row_means)]
        col_means = col_means[np.isfinite(col_means)]
        horizontal_score = np.std(row_means) / (sq + eps) if row_means.size else np.nan
        vertical_score = np.std(col_means) / (sq + eps) if col_means.size else np.nan

        p1, p5, p95, p99 = (
            np.percentile(finite_values, [1, 5, 95, 99])
            if finite_values.size
            else (np.nan, np.nan, np.nan, np.nan)
        )

        result = {
            "width_px": img.shape[1],
            "height_px": img.shape[0],
            "mean_intensity": np.mean(finite_values) if finite_values.size else np.nan,
            "std_intensity": np.std(finite_values) if finite_values.size else np.nan,
            "contrast_p95_minus_p5": p95 - p5,
            "robust_range_p99_minus_p1": p99 - p1,
            "Sa_detrended": sa,
            "Sq_detrended": sq,
            "high_frequency_std": np.std(high_frequency) if high_frequency.size else np.nan,
            "laplacian_variance": (
                np.var(ndi.laplace(processing_img)[finite])
                if np.any(finite) else np.nan
            ),
            "horizontal_streak_proxy": horizontal_score,
            "vertical_streak_proxy": vertical_score,
            "dark_clipped_fraction": (
                np.mean(finite_values <= 0.01) if finite_values.size else np.nan
            ),
            "bright_clipped_fraction": (
                np.mean(finite_values >= 0.99) if finite_values.size else np.nan
            ),
        }
        result.update(self.spot_metrics(min_area, max_area))
        streak_terrace, _ = self.streak_terrace_metrics(
            streak_rows=streak_rows, min_terrace_area=min_terrace_area
        )
        result.update(streak_terrace)
        return self.to_python(result)



    def plot_terrace_labels(self, terrace_labels=None, extent=None, cmap='nipy_spectral'):
                if terrace_labels is None:
                    terrace_labels = self.terrace_labels
                if extent is None:
                    extent = self.scan_bound

                plt.imshow(terrace_labels, cmap=cmap, extent=extent, interpolation="nearest")

                # Label each terrace with its integer terrace label.
                for region_label in np.unique(terrace_labels):
                    if region_label == 0:
                        continue
                    region_mask = terrace_labels == region_label
                    region_center = np.mean(np.argwhere(region_mask), axis=0)
                    if extent is not None:
                        x_min, x_max, y_min, y_max = extent
                        region_center[0] = y_max - (y_max - y_min) * (region_center[0] + 0.5) / terrace_labels.shape[0]   # row 0 is at the top (y_max)
                        region_center[1] = x_min + (x_max - x_min) * (region_center[1] + 0.5) / terrace_labels.shape[1]
                    height_index = int(region_label) - 1
                    
                    if 0 <= height_index < len(self.terrace_heights):
                        height = self.terrace_heights[height_index]
                        if hasattr(self, "terrace_heights_plane_corrected"):
                            corrected_height = self.terrace_heights_plane_corrected[
                                height_index
                            ]-self.terrace_heights_plane_corrected.min()
                            label_text = (
                                f'T{int(region_label)}: {corrected_height:.2f} nm\n'
                                # f'h={height:.3f}\n'
                            )
                        else:
                            label_text = f'T{int(region_label)}\nh={height:.2f}'
                    else:
                        label_text = f'T{int(region_label)}'
                    plt.text(region_center[1], region_center[0], label_text,
                             color='black', fontsize=10, ha='center',
                             va='center')

    def point_nm_to_pixel(self, x_nm, y_nm):
        """Convert a scan-coordinate point (nm) to an image pixel."""
        px = (float(x_nm) - self.scan_bound[0]) / self.scan_unit_x
        py = (self.scan_bound[3] - float(y_nm)) / self.scan_unit_y
        return px, py

    def terrace_for_point_px(self, px, py, ring_radius_px=8, gap_px=2):
        """Return the dominant terrace label around a pixel point and its fraction."""
        px = float(px)
        py = float(py)
        if not np.isfinite(px) or not np.isfinite(py):
            return 0, 0.0

        if px < 0 or py < 0 or px >= self.terrace_labels.shape[1] or py >= self.terrace_labels.shape[0]:
            return 0, 0.0

        cx = int(round(px))
        cy = int(round(py))
        yy, xx = np.ogrid[:self.terrace_labels.shape[0],
                          :self.terrace_labels.shape[1]]
        distance = np.hypot(xx - cx, yy - cy)
        ring = (distance <= ring_radius_px) & (distance >= gap_px)
        around = self.terrace_labels[ring & (self.terrace_labels > 0)]

        if around.size == 0:
            center_x = min(max(cx, 0), self.terrace_labels.shape[1] - 1)
            center_y = min(max(cy, 0), self.terrace_labels.shape[0] - 1)
            center_label = int(self.terrace_labels[center_y, center_x])
            return center_label, 1.0 if center_label > 0 else 0.0

        counts = np.bincount(around)
        terrace = int(counts.argmax())
        fraction = round(float(counts[terrace] / around.size), 2)
        return terrace, fraction

    def terrace_for_point_nm(self, x_nm, y_nm, ring_radius_px=8, gap_px=2):
        """Return the dominant terrace label around an (x_nm, y_nm) point."""
        px, py = self.point_nm_to_pixel(x_nm, y_nm)
        terrace, fraction = self.terrace_for_point_px(
            px, py, ring_radius_px=ring_radius_px, gap_px=gap_px
        )
        return terrace, fraction, px, py


        




    def save_analysis(self, file_path, img_name, result=None, **analyze_kwargs):
        """
        Append one image's results to a JSON Lines file (one record per line).

        If `result` is None, analyze() is run with `analyze_kwargs`.
        Read all records back with: pd.read_json(file_path, lines=True)
        """
        if result is None:
            result = self.analyze(**analyze_kwargs)
        record = {
            "img_name": str(img_name),
            "time": datetime.now().isoformat(timespec="seconds"),
            **self.to_python(result),
        }
        # NaN is not valid JSON; store it as null.
        record = {k: (None if isinstance(v, float) and np.isnan(v) else v)
                  for k, v in record.items()}

        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        return record
