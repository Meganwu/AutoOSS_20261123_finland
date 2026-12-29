from AutoOSS.utils.extract_img_from_sxm import numpy_f4_to_grayscale
import cv2
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Ellipse
from scipy.spatial.distance import cdist

# from .blob_detector import create_blob_detector, pad_image_reflect, detect_blobs_on_padded_image


class mol_property:

    def __init__(self, img, scan_center_x=0, scan_center_y=0, scan_size_w=None, scan_size_h=None, scan_angle=0) -> None:
        '''Img format: img=cv2.imread(img_path); img = cv2.cvtColor(img_large, cv2.COLOR_BGR2GRAY)'''

        if scan_size_w is None:
            scan_size_w = img.shape[0]
        if scan_size_h is None:
            scan_size_h = img.shape[1]

        self.scan_pixels_x = img.shape[0]
        self.scan_pixels_y = img.shape[1]


        self.scan_center_x = scan_center_x
        self.scan_center_y = scan_center_y
        self.scan_size_w = scan_size_w
        self.scan_size_h= scan_size_h
        self.scan_unit_x = self.scan_size_w/self.scan_pixels_x
        self.scan_unit_y = self.scan_size_h/self.scan_pixels_y
        self.scan_bound=[self.scan_center_x-self.scan_size_w/2, self.scan_center_x+self.scan_size_w/2, self.scan_center_y-self.scan_size_h/2, self.scan_center_y+self.scan_size_h/2]
        self.img = numpy_f4_to_grayscale(img)





    def gradient_2d(self, img):
        # Calculate derivatives (differences)  # Like gray
        img=self.remove_line(img)

        denoised = cv2.fastNlMeansDenoising(img, h=10)
        dx = cv2.Sobel(denoised, cv2.CV_64F, 1, 0, ksize=5)
        dy = cv2.Sobel(denoised, cv2.CV_64F, 0, 1, ksize=5)
        magnitude = np.sqrt(dx**2 + dy**2)

        magnitude_f32 = magnitude.astype(np.float32)

        # Optional: Normalize magnitude to 0-255 and convert to uint8 for thresholding
        magnitude_norm = cv2.normalize(magnitude_f32, None, 0, 255, cv2.NORM_MINMAX)
        magnitude_uint8 = magnitude_norm.astype(np.uint8)
            
        return magnitude_uint8 
    

    def remove_line(self, img, method='z_score', z_thres_value=3.0, perc_thres_value=99.5):
        ''' Automatically identify rows with anomalously high intensity and fix them, method default: 'z_score' ('percentile' as a option)'''

        # Compute row-wise mean
        row_means = img.mean(axis=1)

        # Detect anomalous rows using z-score ===
    
        if method=='percentile':
            threshold = np.percentile(row_means, perc_thres_value)
            anomaly_rows = np.where(row_means > threshold)[0]
        elif method=='z_score':
            z_scores = (row_means - row_means.mean()) / row_means.std()
            threshold = z_thres_value  # Z-score threshold, tune as needed
            anomaly_rows = np.where(z_scores > threshold)[0]
        print(f"Anomalous rows: {anomaly_rows}")

        # Inpainting or interpolation ===
        img_fixed = img.copy()
        for r in anomaly_rows:
            if 1 <= r < img.shape[0] - 1:
                img_fixed[r] = ((img[r-1].astype(np.int32) + img[r+1].astype(np.int32)) // 2).astype(np.uint8)

        return img_fixed
    
    def detect_contours(self, method='otsu_gaussian', thres_global=[50, 255], thres_otsu_blur_kernel=5, BlockSize=31, C=-5, gradient=True, tophat_size=31, clip_perc=99.5, open_size=5):
        if gradient:
            self.gradient_img=self.gradient_2d(self.img)

            # blurred = cv2.bilateralFilter(self.gradient_img, d=9, sigmaColor=75, sigmaSpace=75)
            blurred = cv2.GaussianBlur(self.gradient_img, (5, 5), 1.5)
            self.thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, blockSize=BlockSize, C=C)

        else:
            if method == 'otsu':
                self.ret,self.thresh = cv2.threshold(self.img, 0, 255, cv2.THRESH_BINARY+cv2.THRESH_OTSU)
            elif method == 'global':
                self.ret,self.thresh = cv2.threshold(self.img, thres_global[0], thres_global[1], cv2.THRESH_BINARY)
            elif method == 'otsu_gaussian':
                blur = cv2.GaussianBlur(self.img, (thres_otsu_blur_kernel, thres_otsu_blur_kernel), 0)
                self.ret,self.thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY+cv2.THRESH_OTSU)

            elif method == 'tophat':
                # bright features smaller than tophat_size, independent of terraces / dark band
                den = cv2.bilateralFilter(self.img, 5, 40, 40)
                den = cv2.GaussianBlur(den, (5, 5), 0)
                k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (tophat_size, tophat_size))
                enh = cv2.morphologyEx(den, cv2.MORPH_TOPHAT, k)
                # clip so bright streaks don't squash molecule contrast
                hi = max(np.percentile(enh, clip_perc), 1)
                enh = (np.clip(enh, 0, hi) / hi * 255).astype(np.uint8)
                self.ret, self.thresh = cv2.threshold(enh, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                # opening removes 1–2 px-tall scan-line streaks
                k2 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (open_size, open_size))
                self.thresh = cv2.morphologyEx(self.thresh, cv2.MORPH_OPEN, k2)

        # self.contours, _ = cv2.findContours(self.thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

        self.contours, _ = cv2.findContours(self.thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        self.contours_points_num = [len(cnt) for cnt in self.contours]
        self.contours_max = self.contours[np.argmax(self.contours_points_num)]



    def detect_contours_small_img(self):

        h, w = self.img.shape
        den = cv2.bilateralFilter(self.img, d=5, sigmaColor=40, sigmaSpace=40)
        den = cv2.GaussianBlur(den, (7, 7), 0)
        bg = cv2.GaussianBlur(den, (61, 61), 0)
        enh = cv2.normalize(cv2.subtract(bg, den), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)

        # threshold (Otsu or high percentile)
        _, th = cv2.threshold(enh, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # morphological closing to join structures and remove stripes
        ksize = max(3, int(min(h, w) * 0.02))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
        th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, kernel, iterations=2)

        self.contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        self.contours_points_num = [len(cnt) for cnt in self.contours]
        self.contours_max = self.contours[np.argmax(self.contours_points_num)]

    def detect_blobs_large_img(self, mol_area_limit=[0.5, 2], filter_by_color=True, pad=8):

        # preprocess
        den = cv2.bilateralFilter(self.img, d=5, sigmaColor=40, sigmaSpace=40)
        den = cv2.GaussianBlur(den, (7, 7), 0)
        den = cv2.normalize(den, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)

        # detect on background-subtracted img
        bg = cv2.GaussianBlur(den, (61, 61), 0)
        # dark structures become bright
        enh = cv2.subtract(bg, den)
        enh = cv2.normalize(enh, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)

        # padded detection (helps border blobs)

        detector = create_blob_detector(filter_by_color=filter_by_color)
        keypoints = detect_blobs_on_padded_img(enh, detector, pad=pad)

        if len(keypoints)>0:
                print(f"Light blobs detected: {len(keypoints)}")
                self.points_nm=[[kp.pt[0]*self.scan_unit_x+self.scan_bound[0], -kp.pt[1]*self.scan_unit_y+self.scan_bound[3]] for kp in keypoints]
                self.blobs_area=[np.pi * (kp.size/2)**2 * self.scan_unit_x*self.scan_unit_y for kp in keypoints]
                self.blobs_area_selected=[area for area in self.blobs_area if area>mol_area_limit[0] and area<mol_area_limit[1]]
                self.points_nm_selected=[self.points_nm[i] for i in range(len(self.blobs_area)) if self.blobs_area[i]>mol_area_limit[0] and self.blobs_area[i]<mol_area_limit[1]]
                self.keypoints_selected=[keypoints[i] for i in range(len(self.blobs_area)) if self.blobs_area[i]>mol_area_limit[0] and self.blobs_area[i]<mol_area_limit[1]]
        else:
            self.points_nm=[]
            self.blobs_area=[]
            self.blobs_area_selected=[]
            self.points_nm_selected=[]
            self.keypoints_selected=[]


        output = cv2.drawKeypoints(self.img, self.keypoints_selected, np.array([]), (255, 0, 0),
                                cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS)
        plt.imshow(output, cmap='gray', extent=self.scan_bound)

        for i in range(len(self.points_nm_selected)):
            plt.text(self.points_nm_selected[i][0], self.points_nm_selected[i][1], '%.2f' % (self.blobs_area_selected[i]), color='red', fontsize=10)


    

    







    def contour_property(self, cnt=None, round_digit=2):
        
        if cnt is None:
            self.detect_contours()
            cnt = self.contours_max
        self.cnt = cnt
        self.area = cv2.contourArea(cnt)*self.scan_unit_x*self.scan_unit_y
        self.perimeter = cv2.arcLength(cnt, True)*self.scan_unit_x
        self.convexity = cv2.isContourConvex(cnt)
        # approximate as a rectangule
        self.rect_x, self.rect_y, self.rect_w, self.rect_h = cv2.boundingRect(cnt)
        self.rect_x, self.rect_y, self.rect_w, self.rect_h = round(self.rect_x*self.scan_unit_x+self.scan_bound[0], round_digit), round(-self.rect_y*self.scan_unit_x+self.scan_bound[3], round_digit), round(self.rect_w*self.scan_unit_x, round_digit), round(self.rect_h*self.scan_unit_x, round_digit)

        # approximate as a minimum area rectangle
        self.rect_min = cv2.minAreaRect(cnt)
        self.rect_min_x, self.rect_min_y = round(self.rect_min[0][0]*self.scan_unit_x+self.scan_bound[0], round_digit), round(-self.rect_min[0][1]*self.scan_unit_x+self.scan_bound[3], round_digit)
        self.rect_min_w, self.rect_min_h = round(self.rect_min[1][0]*self.scan_unit_x, round_digit), round(self.rect_min[1][1]*self.scan_unit_x, round_digit)
        self.rect_min_angle = round(self.rect_min[2], round_digit)

        # approximate as a circle
        self.circle = cv2.minEnclosingCircle(cnt)
        (self.circle_x, self.circle_y), self.circle_radius = self.circle
        self.circle_x, self.circle_y, self.circle_radius = round(self.circle_x*self.scan_unit_x+self.scan_bound[0], round_digit), round(-self.circle_y*self.scan_unit_x+self.scan_bound[3], round_digit), round(self.circle_radius*self.scan_unit_x, round_digit)

        # approximate as a ellipse
        self.ellipse = cv2.fitEllipse(cnt) # (center_x, center_y), (width, height), angle
        self.ellipse_x, self.ellipse_y = round(self.ellipse[0][0]*self.scan_unit_x+self.scan_bound[0], round_digit), round(-self.ellipse[0][1]*self.scan_unit_x+self.scan_bound[3], round_digit)
        self.ellipse_width, self.ellipse_height = round(self.ellipse[1][0]*self.scan_unit_x, round_digit), round(self.ellipse[1][1]*self.scan_unit_x, round_digit)
        self.ellipse_angle = round(self.ellipse[2], round_digit)

    def center_points_from_contour(self, mode='small', dist_thres=1.8, mol_area_limit=[1.5, 2.8], mol_circularity_limit=[0.001, 1.6], ellipse_ratio_thres=[0.5, 2.0], round_digit=2, plot_graph=True, BlockSize=31, C=-5, gradient=False):
        '''select contours based on the area and circularity'''
        selected_points_from_contours=[]
        detect_mols_from_contours=[]
        detect_mols_center_from_contours=[]
        if mode=='small':
            self.detect_contours_small_img()
        else:
            self.detect_contours(BlockSize=BlockSize, C=C, gradient=gradient)  # Detect contours from the image
        for i in range(len(self.contours)):
            if self.contours_points_num[i]>5:
                cnt = self.contours[i]
                ellipse = cv2.fitEllipse(cnt) # (center_x, center_y), (width, height), angle
                ellipse_x, ellipse_y = round(ellipse[0][0]*self.scan_unit_x+self.scan_bound[0], round_digit), round(-ellipse[0][1]*self.scan_unit_x+self.scan_bound[3], round_digit)
                ellipse_width, ellipse_height = round(ellipse[1][0]*self.scan_unit_x, round_digit), round(ellipse[1][1]*self.scan_unit_x, round_digit)
                ellipse_angle = round(ellipse[2], round_digit)
                selected_points_from_contours.append([ellipse_x, ellipse_y])
                area = cv2.contourArea(cnt)*self.scan_unit_x*self.scan_unit_y
                perimeter = cv2.arcLength(cnt, True)*self.scan_unit_x
                circularity = 4 * np.pi * area / (perimeter**2)
                ellipse_ratio = float(ellipse_width)/float(ellipse_height) if ellipse_height>0 else 0
                
                # if plot_graph:
                #     plt.scatter(ellipse_x, ellipse_y, s=10, c='b')
                if area>mol_area_limit[0] and area<mol_area_limit[1] and circularity>mol_circularity_limit[0] and circularity<mol_circularity_limit[1] and ellipse_ratio<ellipse_ratio_thres[1] and ellipse_ratio>ellipse_ratio_thres[0]: # and np.abs(ellipse_width-ellipse_height)<0.4:

                    detect_mols_from_contours.append(ellipse)
                    detect_mols_center_from_contours.append([ellipse_x, ellipse_y])
                    # if plot_graph:
                    #     cv2.ellipse(self.img, ellipse, (255, 0, 0), 2)
                    #     plt.gca().add_patch(Ellipse((ellipse_x, ellipse_y), width=ellipse_width, height=ellipse_height, angle=ellipse_angle, color='yellow', fill=False))
                    #plt.scatter(ellipse_x, ellipse_y, s=10, c='b')
                    print(f"Contour {i}: ellipse_width: {ellipse_width} nm, ellipse_height: {ellipse_height} nm")
                    
                    self.plot_contour(cnt)

        if plot_graph:
            plt.imshow(self.img, cmap='gray', extent=self.scan_bound)
            plt.ylim(self.scan_bound[2], self.scan_bound[3])
            plt.xlim(self.scan_bound[0], self.scan_bound[1])
        self.selected_points_from_contours = selected_points_from_contours
        self.detect_mols_from_contours = detect_mols_from_contours
        self.detect_mols_center_from_contours = detect_mols_center_from_contours
        self.mol_candidates=self.detect_mols_center_from_contours
        self.mol_candidates_obs=self.selected_points_from_contours # nm
        self.mol_obs=[mol for mol in self.mol_candidates_obs if mol not in self.mol_candidates]
        return self.mol_candidates, self.mol_obs, self.mol_candidates_obs


 
    

    def plot_contour(self, cnt=None, color=(255, 0, 0), thickness=1, ellipse=True, rect=False, circle=False, text=True):
        self.contour_property(cnt=cnt)
        cv2.drawContours(self.img, self.cnt, 0, color, thickness)
        cv2.ellipse(self.img, self.ellipse, color, thickness)
        plt.imshow(self.img, extent=self.scan_bound)
        #plt.scatter(self.ellipse_x, self.ellipse_y, c='blue', s=20)
        if text:
            # plt.text(self.ellipse_x, self.ellipse_y, 'w: %.2f h: %.2f ang: %.2f area: %.2f' % (self.ellipse_width, self.ellipse_height, self.ellipse_angle, self.area), color='red', fontsize=10)
             #plt.text(self.ellipse_x, self.ellipse_y, 'area: %.2f' % (self.area), color='red', fontsize=10)
             plt.text(self.ellipse_x, self.ellipse_y, '%.2f' % (self.area), color='yellow', fontsize=10)

             

    

    def detect_edges(self, light_limit=[100, 200], blur_kernel=5) -> tuple:

        # Display original image


        # Blur the image for better edge detection
        img_blur= cv2.GaussianBlur(self.img, (blur_kernel,blur_kernel), 0) 
        
        # Sobel Edge Detection
        sobelx = cv2.Sobel(src=img_blur, ddepth=cv2.CV_64F, dx=1, dy=0, ksize=5) # Sobel Edge Detection on the X axis
        sobely = cv2.Sobel(src=img_blur, ddepth=cv2.CV_64F, dx=0, dy=1, ksize=5) # Sobel Edge Detection on the Y axis
        sobelxy = cv2.Sobel(src=img_blur, ddepth=cv2.CV_64F, dx=1, dy=1, ksize=5) # Combined X and Y Sobel Edge Detection
        # Display Sobel Edge Detection Images
        
        # Canny Edge Detection
        self.edges = cv2.Canny(image=img_blur, threshold1=light_limit[0], threshold2=light_limit[1]) # Canny Edge Detection

    
    
    def select_points(self, shape_type='blob', dist_thres=1.8, light_limit=[50, 150], s=10, plot_graph=True):
        '''selct points from detected edges for large image (such as 250 nm) and select points from dectected blobs for small image (such as 10 nm)
        shape_type: 'blob' or 'edge'
        dist_thres: the distance threshold between two points (approximate to molecule size)
        light_limit: the light limit for selecting blob points
        plot_graph: plot the selected points on the image
        '''
        
        if shape_type=='edge':
            self.detect_edges()
            detect_mols=np.where(self.edges>0)
        else:
            detect_mols=np.where(self.img>light_limit[1])

        
        data_mols ={'x': detect_mols[1], 'y': detect_mols[0]}
        data_mols=pd.DataFrame(data_mols)
        data_mols=data_mols.drop_duplicates(ignore_index=True)

        selected_points=[]
        selected_points.append([data_mols.x[0], data_mols.y[0]])
        if plot_graph:
            plt.imshow(self.img, extent=self.scan_bound)
            plt.scatter(self.scan_bound[0]+self.scan_unit_x*data_mols.x[0], self.scan_bound[3]-self.scan_unit_x*data_mols.y[0])
        for i in range(len(data_mols)):
            selected_points_array=np.array(selected_points)
            if np.sqrt((data_mols.x[i]-selected_points_array[:, 0])**2+(data_mols.y[i]-selected_points_array[:, 1])**2).min()*self.scan_unit_x>dist_thres:
                selected_points.append([data_mols.x[i], data_mols.y[i]])
                if plot_graph:
                    plt.scatter(self.scan_bound[0]+self.scan_unit_x*data_mols.x[i],self.scan_bound[3]-self.scan_unit_x*data_mols.y[i], s=s)

        if plot_graph:
            plt.xlim(self.scan_bound[0], self.scan_bound[1])
            plt.ylim(self.scan_bound[2], self.scan_bound[3])


        self.selected_points_nm=[[selected_points[i][0]*self.scan_unit_x+self.scan_bound[0], self.scan_bound[3]-selected_points[i][1]*self.scan_unit_x] for i in range(len(selected_points))]
        return self.selected_points_nm
    
    def detect_mol_from_points(self, mol_dist_thres=2.5):
        '''select indivisal molecules from selected points (absolute position in points))'''
        self.select_points(plot_graph=False)
        mol_points=[]
        dist=cdist(np.array(self.selected_points_nm), np.array(self.selected_points_nm))
        for i in range(len(self.selected_points_nm)):
            if len(np.nonzero(dist[i])[0])>0:
                mol_min_dist = np.min(dist[i][np.nonzero(dist[i])])
                if mol_min_dist>mol_dist_thres:
                    mol_points.append(self.selected_points_nm[i])
        return mol_points



    # def create_blob_detector(self,dark=True, min_area=400, max_area=10000, 
    #                         filter_circularity=True, min_circularity=0.75):
    #     """
    #     Detect blobs with OpenCV SimpleBlobDetector.
    #     - gray: single-channel uint8 img
    #     - dark=True -> detect dark blobs; False -> detect bright blobs
    #     Returns: list of (x, y, radius, response)
    #     """
    #     params = cv2.SimpleBlobDetector_Params()
    #     params.filterByArea = True
    #     params.minArea = min_area
    #     params.maxArea = max_area
    #     params.filterByColor = True
    #     params.blobColor = 0 if dark else 255
    #     if filter_circularity:
    #         params.filterByCircularity = True
    #         params.minCircularity = min_circularity
    #     # disable other filters by default
    #     params.filterByConvexity = False
    #     # params.filterByInertia = False
    #     params.thresholdStep = 5

    #     ver = cv2.__version__.split('.')
    #     detector = None
    #     if int(ver[0]) < 3:
    #         detector = cv2.SimpleBlobDetector(params)
    #     else:
    #         detector = cv2.SimpleBlobDetector_create(params)

    #     return detector

    # def detect_blobs(self, mol_area_limit=[1.5, 2.8]):

    #     pred_im = cv2.GaussianBlur(self.img, (7, 7), 0)
    #     detector_dark = self.create_blob_detector()
    #     keypoints_dark = detector_dark.detect(pred_im)
    #     detector_light = self.create_blob_detector(dark=False)
    #     keypoints_light = detector_light.detect(pred_im)

    #     if len(keypoints_dark)>0:
    #         print(f"Dark blobs detected: {len(keypoints_dark)}")
    #         self.dark_points_nm=[[kp.pt[0]*self.scan_unit_x+self.scan_center_x-self.scan_len_x/2, -kp.pt[1]*self.scan_unit_x+self.scan_center_y] for kp in keypoints_dark]
    #         self.dark_blobs_area=[np.pi * (kp.size/2)**2 * self.scan_unit_x**2 for kp in keypoints_dark]
    #         self.dark_blobs_area_selected=[area for area in self.dark_blobs_area if area>mol_area_limit[0] and area<mol_area_limit[1]]
    #         self.dark_points_nm_selected=[self.dark_points_nm[i] for i in range(len(self.dark_blobs_area)) if self.dark_blobs_area[i]>mol_area_limit[0] and self.dark_blobs_area[i]<mol_area_limit[1]]
    #         self.keypoints_dark_selected=[keypoints_dark[i] for i in range(len(self.dark_blobs_area)) if self.dark_blobs_area[i]>mol_area_limit[0] and self.dark_blobs_area[i]<mol_area_limit[1]]
    #     else:
    #         self.dark_points_nm=[]
    #         self.dark_blobs_area=[]
    #         self.dark_blobs_area_selected=[]
    #         self.dark_points_nm_selected=[]
    #         self.keypoints_dark_selected=[]
    #     if len(keypoints_light)>0:
    #         print(f"Light blobs detected: {len(keypoints_light)}")
    #         self.light_points_nm=[[kp.pt[0]*self.scan_unit_x+self.scan_center_x-self.scan_len_x/2, -kp.pt[1]*self.scan_unit_x+self.scan_center_y] for kp in keypoints_light]
    #         self.light_blobs_area=[np.pi * (kp.size/2)**2 * self.scan_unit_x**2 for kp in keypoints_light]
    #         self.light_blobs_area_selected=[area for area in self.light_blobs_area if area>mol_area_limit[0] and area<mol_area_limit[1]]
    #         self.light_points_nm_selected=[self.light_points_nm[i] for i in range(len(self.light_blobs_area)) if self.light_blobs_area[i]>mol_area_limit[0] and self.light_blobs_area[i]<mol_area_limit[1]]
    #         self.keypoints_light_selected=[keypoints_light[i] for i in range(len(self.light_blobs_area)) if self.light_blobs_area[i]>mol_area_limit[0] and self.light_blobs_area[i]<mol_area_limit[1]]
    #     else:
    #         self.light_points_nm=[]
    #         self.light_blobs_area=[]
    #         self.light_blobs_area_selected=[]
    #         self.light_points_nm_selected=[]
    #         self.keypoints_light_selected=[]

    #     output = cv2.drawKeypoints(self.img, self.keypoints_dark_selected, np.array([]), (0, 0, 255),
    #                             cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS)
    #     output = cv2.drawKeypoints(output, self.keypoints_light_selected, np.array([]), (255, 0, 0),
    #                             cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS)
    #     plt.imshow(output, cmap='gray', extent=[self.scan_center_x-self.scan_len_x/2, self.scan_center_x+self.scan_len_x/2, self.scan_center_y-self.scan_len_x, self.scan_center_y])

    #     for i in range(len(self.dark_points_nm_selected)):
    #         plt.text(self.dark_points_nm_selected[i][0], self.dark_points_nm_selected[i][1], '%.2f' % (self.dark_blobs_area_selected[i]), color='blue', fontsize=10)
    #     for i in range(len(self.light_points_nm_selected)):
    #         plt.text(self.light_points_nm_selected[i][0], self.light_points_nm_selected[i][1], '%.2f' % (self.light_blobs_area_selected[i]), color='red', fontsize=10)
    #     # plt.show()



def create_blob_detector(filter_by_color = False, dark=False, min_area=20, max_area=2000, 
                        filter_circularity=True, min_circularity=0.8,
                        min_dist_between_blobs = 12):
    """
    Detect blobs with OpenCV SimpleBlobDetector.
      - gray: single-channel uint8 img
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

def pad_img_reflect(img, pad):
    return cv2.copyMakeBorder(img, pad, pad, pad, pad, borderType=cv2.BORDER_REFLECT_101)

def detect_blobs_on_padded_img(gray, detector, pad):
    """
    Pad img, run SimpleBlobDetector, and map keypoints back to original coords.
      - gray: original uint8 grayscale
      - detector: cv2.SimpleBlobDetector created to expect bright blobs
      - pad: number of pixels padded on each side
    Returns: list of mapped keypoints (with .pt using original coordinates)
    """
    padded = pad_img_reflect(gray, pad)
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











