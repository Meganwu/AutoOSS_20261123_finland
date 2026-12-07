import cv2
import numpy as np
import glob
import os
import time
from matplotlib import pyplot as plt
from skimage import feature, color, io
# from extract_img_from_sxm import extract_scan_from_sxm

def create_blob_detector(filter_by_color = True, dark=False, min_area=20, max_area=2000, 
                        filter_circularity=True, min_circularity=0.8,
                        min_dist_between_blobs = 12):
    """
    Detect blobs with OpenCV SimpleBlobDetector.
      - gray: single-channel uint8 image
      - dark=True -> detect dark blobs; False -> detect bright blobs
    Returns: list of (x, y, radius, response)
    """
    params = cv2.SimpleBlobDetector_Params()
    params.filterByArea = True
    params.minArea = min_area
    params.maxArea = max_area
    params.filterByColor = filter_by_color
    params.blobColor = 0 if dark else 255
    if filter_circularity:
        params.filterByCircularity = True
        params.minCircularity = min_circularity

    params.filterByConvexity = True
    params.minConvexity = 0.8

    params.filterByInertia = True
    params.minInertiaRatio = 0.4

    params.minDistBetweenBlobs = min_dist_between_blobs
    params.thresholdStep = 5

    ver = cv2.__version__.split('.')
    detector = None
    if int(ver[0]) < 3:
        detector = cv2.SimpleBlobDetector(params)
    else:
        detector = cv2.SimpleBlobDetector_create(params)

    return detector

def pad_image_reflect(img, pad):
    return cv2.copyMakeBorder(img, pad, pad, pad, pad, borderType=cv2.BORDER_REFLECT_101)

def detect_blobs_on_padded_image(gray, detector, pad):
    """
    Pad image, run SimpleBlobDetector, and map keypoints back to original coords.
      - gray: original uint8 grayscale
      - detector: cv2.SimpleBlobDetector created to expect bright blobs
      - pad: number of pixels padded on each side
    Returns: list of mapped keypoints (with .pt using original coordinates)
    """
    padded = pad_image_reflect(gray, pad)
    kps = detector.detect(padded)
    mapped = []
    h, w = gray.shape
    for kp in kps:
        x_p, y_p = kp.pt
        # map back (subtract pad)
        x = x_p - pad
        y = y_p - pad
        # create a new keypoint object with adjusted coordinates
        new_kp = cv2.KeyPoint(x, y, kp.size, kp.angle, kp.response, kp.octave, kp.class_id)
        if 0 <= x < w and 0 <= y < h:
            mapped.append(new_kp)
    return mapped

def process_normal_blobs(image, detector):
    # preprocess
    den = cv2.bilateralFilter(image, d=5, sigmaColor=40, sigmaSpace=40)
    den = cv2.GaussianBlur(den, (7, 7), 0)
    den = cv2.normalize(den, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)

    # detect on background-subtracted image
    bg = cv2.GaussianBlur(den, (61, 61), 0)
    # dark structures become bright
    enh = cv2.subtract(bg, den)
    enh = cv2.normalize(enh, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)

    # padded detection (helps border blobs)
    pad = 8
    keypoints = detect_blobs_on_padded_image(enh, detector, pad=pad)

    return keypoints

def detect_large_blobs(image):
    h, w = image.shape
    den = cv2.bilateralFilter(image, d=5, sigmaColor=40, sigmaSpace=40)
    den = cv2.GaussianBlur(den, (7, 7), 0)
    bg = cv2.GaussianBlur(den, (61, 61), 0)
    enh = cv2.normalize(cv2.subtract(bg, den), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)

    # threshold (Otsu or high percentile)
    _, th = cv2.threshold(enh, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # morphological closing to join structures and remove stripes
    ksize = max(3, int(min(h, w) * 0.02))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return contours


def process_large_blobs(image):
    image_area = image.shape[0] * image.shape[1]
    contours = detect_large_blobs(image)
    contours_sorted = sorted(contours, key=cv2.contourArea, reverse=True)
    top3 = contours_sorted[:3]

    circular_threshold = 0.15
    big_blobs = []
    for i, c in enumerate(top3):
        area = cv2.contourArea(c)
        # Skip small potential blobs
        if area < 1e-8 or image_area // area > 60:
            continue
        perim = cv2.arcLength(c, True)
        circ = 0.0
        if perim > 1e-6:
            circ = 4 * np.pi * area / (perim * perim)
        if circ >= circular_threshold:
            big_blobs.append((c, circ))

    circle_contours = []
    for c, circ in big_blobs:
        (x, y), r = cv2.minEnclosingCircle(c)
        radius = int(round(r))
        cx, cy = int(round(x)), int(round(y))
        pts = cv2.ellipse2Poly((cx, cy), (radius, radius), 0, 0, 360, 2)  # polygon approx of circle
        pts = pts.reshape((-1, 1, 2)).astype(np.int32)
        circle_contours.append(pts)

    # Hard fallback
    if len(big_blobs) == 0:
        area_px = image_area * 0.06
        radius = int(round(np.sqrt(area_px / np.pi)))
        h, w = image.shape[:2]
        cx, cy = w // 2, h // 2
        pts = cv2.ellipse2Poly((cx, cy), (radius, radius), 0, 0, 360, 2)
        pts = pts.reshape((-1, 1, 2)).astype(np.int32)
        circle_contours.append(pts)

    return circle_contours

# if __name__ == "__main__":
#     base_scan_len = 1e-8
#     normal_blob_detector = create_blob_detector()

#     for sxm_file in glob.glob("label_co_metal_tip/metal_tip/size_3nm/*.sxm"):

#         image, scan_mid_x, scan_mid_y, scan_len_x, scan_len_y, scan_angle = extract_scan_from_sxm(
#             sxm_file, params_show=True
#         ) 

#         if base_scan_len // scan_len_x > 2:
#             circle_contours = process_large_blobs(image)
#             output = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
#             color = (255,0,0)
#             cv2.drawContours(output, circle_contours, -1, color, thickness=2)
#         else:
#             keypoints = process_normal_blobs(image, normal_blob_detector)    
#             output = cv2.drawKeypoints(
#                 image, keypoints, np.array([]), (0, 0, 255),
#                 cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS
#             )
        
#         cv2.imwrite(f"results/output_{os.path.basename(sxm_file)}.jpg", output)
