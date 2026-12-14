import json
from datetime import datetime
from pathlib import Path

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
        self.img = img
        # Grayscale floats in [0, 1], used by the quality metrics below.
        self.img_norm = self.normalize(img)

    @staticmethod
    def normalize(img):
        """Convert a grayscale (or BGR) image to float64 in [0, 1]."""
        img = np.asarray(img)
        if img.ndim == 3:
            img = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2GRAY)
        if np.issubdtype(img.dtype, np.integer):
            return img.astype(np.float64) / np.iinfo(img.dtype).max
        img = img.astype(np.float64)
        if img.max() > 1.0 or img.min() < 0.0:
            img = (img - img.min()) / max(img.max() - img.min(), 1e-12)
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

    def remove_plane(self):
        """Remove a best-fit plane before computing texture metrics."""
        img = self.img_norm
        y, x = np.indices(img.shape)
        design = np.column_stack(
            (x.ravel(), y.ravel(), np.ones(img.size))
        )
        coefficients, *_ = np.linalg.lstsq(design, img.ravel(), rcond=None)
        plane = (design @ coefficients).reshape(img.shape)
        return img - plane

    def spot_metrics(self, min_area, max_area):
        """
        Estimate bright-spot count and size using an Otsu threshold.

        This simple detector may include large boundaries or miss dim spots.
        """
        img = self.img_norm
        threshold = filters.threshold_otsu(img)
        mask = img > threshold
        labels = measure.label(mask, connectivity=2)

        areas = [
            region.area
            for region in measure.regionprops(labels)
            if min_area <= region.area <= max_area
        ]

        return self.to_python({
            "spot_threshold": threshold,
            "spot_count": len(areas),
            "spot_density_per_10000_px": len(areas) * 10000 / img.size,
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

        # 1. Streaks: what the vertical median filter removes.
        destreaked = ndi.median_filter(img, size=(streak_rows, 1))
        streak_residual = img - destreaked
        # Screenshots are often upscaled (duplicated rows/cols), which makes
        # most residuals exactly 0; estimate noise from the non-zero ones.
        nonzero = streak_residual[streak_residual != 0]
        noise = max(self.robust_std(nonzero) if nonzero.size else 0.0, 1e-6)
        streak_mask = np.abs(streak_residual) > streak_k * noise
        streak_row_fraction = streak_mask.mean(axis=1)

        # 2. Step edges: strong gradients in the de-streaked image.
        gy, gx = np.gradient(ndi.gaussian_filter(destreaked, edge_sigma))
        gradient = np.hypot(gx, gy)
        edge_threshold = max(filters.threshold_otsu(gradient),
                             3 * np.median(gradient))
        edge_mask = gradient > edge_threshold

        # 3. Terraces: large flat regions between the edges.
        #    Roughness = robust RMS after fitting a plane to each terrace,
        #    so step heights and adsorbates barely affect it.
        labels = measure.label(~edge_mask, connectivity=1)
        terrace_labels = np.zeros_like(labels)
        areas, roughness = [], []
        for region in measure.regionprops(labels):
            if region.area < min_terrace_area:
                continue
            rows, cols = region.coords.T
            z = destreaked[rows, cols]
            design = np.column_stack((cols, rows, np.ones(z.size)))
            coefficients, *_ = np.linalg.lstsq(design, z, rcond=None)
            roughness.append(self.robust_std(z - design @ coefficients))
            areas.append(region.area)
            terrace_labels[rows, cols] = len(areas)

        areas = np.asarray(areas, dtype=float)
        has_terraces = areas.size > 0

        metrics = {
            "streak_fraction": streak_mask.mean(),
            "streak_row_count": int(np.sum(streak_row_fraction > 0.2)),
            "streak_amplitude": np.sqrt(np.mean(streak_residual ** 2)),
            "step_edge_density": edge_mask.mean(),
            "terrace_count": int(areas.size),
            "terrace_mean_area_px": areas.mean() if has_terraces else np.nan,
            "terrace_largest_fraction": (
                areas.max() / img.size if has_terraces else np.nan
            ),
            "terrace_roughness": (
                np.average(roughness, weights=areas) if has_terraces else np.nan
            ),
        }
        maps = {
            "destreaked": destreaked,
            "streak_mask": streak_mask,
            "edge_mask": edge_mask,
            "terrace_labels": terrace_labels,
        }
        self.destreaked = destreaked
        self.streak_mask = streak_mask
        self.edge_mask = edge_mask
        self.terrace_labels = terrace_labels
        return self.to_python(metrics), maps

    def analyze(self, min_area=10, max_area=1000, streak_rows=5, min_terrace_area=500):
        img = self.img_norm
        residual = self.remove_plane()
        centered = residual - residual.mean()

        # Sa and Sq are computed after removing a best-fit plane.
        sa = np.mean(np.abs(centered))
        sq = np.sqrt(np.mean(centered ** 2))

        # High-frequency residual: a noise/texture proxy, not pure noise.
        high_frequency = img - ndi.gaussian_filter(img, sigma=1)

        # Row/column mean variation, relative to total detrended variation.
        # Large objects can also increase these scores: inspect the ROI.
        eps = 1e-12
        horizontal_score = np.std(centered.mean(axis=1)) / (sq + eps)
        vertical_score = np.std(centered.mean(axis=0)) / (sq + eps)

        p1, p5, p95, p99 = np.percentile(img, [1, 5, 95, 99])

        result = {
            "width_px": img.shape[1],
            "height_px": img.shape[0],
            "mean_intensity": np.mean(img),
            "std_intensity": np.std(img),
            "contrast_p95_minus_p5": p95 - p5,
            "robust_range_p99_minus_p1": p99 - p1,
            "Sa_detrended": sa,
            "Sq_detrended": sq,
            "high_frequency_std": np.std(high_frequency),
            "laplacian_variance": np.var(ndi.laplace(img)),
            "horizontal_streak_proxy": horizontal_score,
            "vertical_streak_proxy": vertical_score,
            "dark_clipped_fraction": np.mean(img <= 0.01),
            "bright_clipped_fraction": np.mean(img >= 0.99),
        }
        result.update(self.spot_metrics(min_area, max_area))
        streak_terrace, _ = self.streak_terrace_metrics(
            streak_rows=streak_rows, min_terrace_area=min_terrace_area
        )
        result.update(streak_terrace)
        return self.to_python(result)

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
