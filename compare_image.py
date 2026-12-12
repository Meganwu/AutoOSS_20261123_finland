#!/usr/bin/env python3

import argparse
from pathlib import Path

import imageio.v3 as iio
import numpy as np
import pandas as pd
from scipy import ndimage as ndi
from skimage import color, filters, measure


SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


def load_grayscale(path):
    """Load an image and convert it to grayscale floats in [0, 1]."""
    image = np.asarray(iio.imread(path))

    if image.ndim == 3:
        if image.shape[-1] not in (3, 4):
            raise ValueError(f"Unsupported image shape: {image.shape}")
        image = color.rgb2gray(image[..., :3])
    elif image.ndim == 2:
        if np.issubdtype(image.dtype, np.integer):
            image = image.astype(np.float64) / np.iinfo(image.dtype).max
        else:
            image = image.astype(np.float64)
    else:
        raise ValueError(f"Unsupported image shape: {image.shape}")

    if not np.all(np.isfinite(image)):
        raise ValueError("Image contains NaN or infinite values.")

    return image.astype(np.float64)


def crop_roi(image, roi):
    """Crop using x, y, width, height in pixels."""
    if roi is None:
        return image

    x, y, width, height = roi
    if x < 0 or y < 0 or width <= 0 or height <= 0:
        raise ValueError("ROI must have non-negative x/y and positive width/height.")
    if x + width > image.shape[1] or y + height > image.shape[0]:
        raise ValueError("ROI extends outside the image.")

    return image[y:y + height, x:x + width]


def remove_plane(image):
    """Remove a best-fit plane before computing texture metrics."""
    y, x = np.indices(image.shape)
    design = np.column_stack(
        (x.ravel(), y.ravel(), np.ones(image.size))
    )
    coefficients, *_ = np.linalg.lstsq(design, image.ravel(), rcond=None)
    plane = (design @ coefficients).reshape(image.shape)
    return image - plane


def spot_metrics(image, min_area, max_area):
    """
    Estimate bright-spot count and size using an Otsu threshold.

    This simple detector may include large boundaries or miss dim spots.
    """
    threshold = filters.threshold_otsu(image)
    mask = image > threshold
    labels = measure.label(mask, connectivity=2)

    areas = [
        region.area
        for region in measure.regionprops(labels)
        if min_area <= region.area <= max_area
    ]

    return {
        "spot_threshold": threshold,
        "spot_count": len(areas),
        "spot_density_per_10000_px": len(areas) * 10000 / image.size,
        "spot_mean_area_px": np.mean(areas) if areas else np.nan,
    }


def analyze(image, min_area, max_area):
    residual = remove_plane(image)
    centered = residual - residual.mean()

    # Sa and Sq are computed after removing a best-fit plane.
    sa = np.mean(np.abs(centered))
    sq = np.sqrt(np.mean(centered ** 2))

    # High-frequency residual: a noise/texture proxy, not pure noise.
    high_frequency = image - ndi.gaussian_filter(image, sigma=1)

    # Row/column mean variation, relative to total detrended variation.
    # Large objects can also increase these scores: inspect the ROI.
    eps = 1e-12
    horizontal_score = np.std(centered.mean(axis=1)) / (sq + eps)
    vertical_score = np.std(centered.mean(axis=0)) / (sq + eps)

    p1, p5, p95, p99 = np.percentile(image, [1, 5, 95, 99])

    result = {
        "width_px": image.shape[1],
        "height_px": image.shape[0],
        "mean_intensity": np.mean(image),
        "std_intensity": np.std(image),
        "contrast_p95_minus_p5": p95 - p5,
        "robust_range_p99_minus_p1": p99 - p1,
        "Sa_detrended": sa,
        "Sq_detrended": sq,
        "high_frequency_std": np.std(high_frequency),
        "laplacian_variance": np.var(ndi.laplace(image)),
        "horizontal_streak_proxy": horizontal_score,
        "vertical_streak_proxy": vertical_score,
        "dark_clipped_fraction": np.mean(image <= 0.01),
        "bright_clipped_fraction": np.mean(image >= 0.99),
    }
    result.update(spot_metrics(image, min_area, max_area))
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Compare image texture and imaging-quality proxies."
    )
    parser.add_argument("folder", type=Path, help="Folder containing images")
    parser.add_argument("--output", default="image_comparison.csv")
    parser.add_argument(
        "--roi",
        type=int,
        nargs=4,
        metavar=("X", "Y", "WIDTH", "HEIGHT"),
        help="Optional common rectangular region in pixels",
    )
    parser.add_argument("--min-area", type=int, default=5)
    parser.add_argument("--max-area", type=int, default=2000)
    args = parser.parse_args()

    if not args.folder.is_dir():
        parser.error(f"Not a directory: {args.folder}")
    if args.min_area < 1 or args.max_area < args.min_area:
        parser.error("Area limits must satisfy 1 <= min-area <= max-area.")

    paths = sorted(
        path for path in args.folder.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    if not paths:
        parser.error("No supported images found.")

    results = []
    for path in paths:
        try:
            image = crop_roi(load_grayscale(path), args.roi)
            if min(image.shape) < 3:
                raise ValueError("Image or ROI must be at least 3 × 3 pixels.")
            results.append({
                "filename": path.name,
                **analyze(image, args.min_area, args.max_area),
            })
            print(f"Processed: {path.name}")
        except Exception as exc:
            print(f"Skipped {path.name}: {exc}")

    if not results:
        raise SystemExit("No images were successfully processed.")

    df = pd.DataFrame(results)
    df.to_csv(args.output, index=False)
    print(f"\nSaved results to {args.output}")
    print(df.to_string(index=False, float_format=lambda x: f"{x:.4f}"))


if __name__ == "__main__":
    main()
