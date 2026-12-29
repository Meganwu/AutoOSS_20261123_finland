from .nanonis_sxm import SXM, STS, create_map, open_file, organise_spectra
import cv2
import numpy as np
 
def numpy_f4_to_grayscale(img_array):
    """Converts a big-endian float32 numpy array to an OpenCV grayscale image."""
    # Convert from big-endian to little-endian float32
    img_little_endian = img_array.astype('<f4')  # '<f4' is little-endian float32
 
    # Normalize the array to 0-255
    img_normalized = cv2.normalize(img_little_endian, None, 0, 255, cv2.NORM_MINMAX)
 
    # Convert to 8-bit grayscale (uint8)
    img_gray = cv2.convertScaleAbs(img_normalized)
 
    return img_gray
 
 
def extract_scan_from_sxm(filepath=None, params_show=False, gray_scale=True):
    sxm_file=SXM(filepath)
    sxm_img=sxm_file.data[0] # keep the same as Framegrab(31, 1) in nanonis
 
    if gray_scale:
        img_gray=numpy_f4_to_grayscale(sxm_img)        # convert to grayscale within (0, 255) for opencv analysis
    else:
        img_gray = sxm_img
    if params_show:
        scan_center_x, scan_center_y = sxm_file.header['SCAN_OFFSET']
        scan_size_w, scan_size_h =sxm_file.header['SCAN_RANGE']
        scan_angle=sxm_file.header['SCAN_ANGLE']
        scan_center_x, scan_center_y, scan_size_w, scan_size_h=scan_center_x*1e9, scan_center_y*1e9, scan_size_w*1e9, scan_size_h*1e9 # Convert this to nm
        return img_gray, scan_center_x, scan_center_y, scan_size_w, scan_size_h, scan_angle
    else:
        return img_gray
   
    



