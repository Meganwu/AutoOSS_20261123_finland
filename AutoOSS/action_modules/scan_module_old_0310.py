#! /usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Nian Wu
# Date: 2025-12-03
# Description: Module for scanning task with Nanonis controller

import sys
sys.path.append("c:\\Users\\wun2\\github\\AutoOSS_20251126")
import os
import time
from ast import literal_eval
import numpy as np
import matplotlib.pyplot as plt

from AutoOSS.img_modules.img_attrib import mol_property
from AutoOSS.utils.extract_img_from_sxm import extract_scan_from_sxm, numpy_f4_to_grayscale
from AutoOSS.nanonisTCP.nanonisController import nanonisController
from tqdm import tqdm
import pickle
import cv2
import torch




class ScanModule(nanonisController):

    # Default parameters (class-level constant)
    DEFAULT_PARAMS = {
        "Scan_area": [-30, 30, -30, 30],         # (X_start, X_end, Y_start, Y_end) in nm
        "Scan_center_x": 0,                      # (X_center) in nm
        "Scan_center_y": 0,                      # (Y_center) in nm
        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_size_h": 20,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees
        "Scan_pixels": 256,                     # Number of pixels in scan image
        "Scan_speed": 7.3,                      # Scan speed in nm/s
        "Scan_bias": 1.0,                      # Sample bias in V
        "Scan_current": 0.002,                    # Tunneling current setpoint in nA
        "Scan_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Scan_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Scan_direction": "down",              # Scan direction: 'up' or 'down'
        "Scan_proportional_gain": 0.0012,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0001,           # Scan time constant in s
        "Scan_save_name": "SPM_before_",  # Series name for saving scans
    }

    def __init__(self, nano_control: nanonisController, params_dict=None, **kwargs):
        super().__init__()

        self.nano_control=nano_control

        # Start from default params

        
        x, y, w, h, angle = self.nano_control.Scan.FrameGet()

        self.DEFAULT_PARAMS['Scan_center_x'], self.DEFAULT_PARAMS['Scan_center_y'], self.DEFAULT_PARAMS['Scan_size_w'], self.DEFAULT_PARAMS['Scan_size_h'], self.DEFAULT_PARAMS['Scan_angle'] = x*1e9, y*1e9, w*1e9, h*1e9, angle
        self.current_params = dict(self.DEFAULT_PARAMS)
        # Override with user-provided kwargs
        self.current_params.update(kwargs)

        # Convert dict to attributes
        for key, value in self.current_params.items():
            setattr(self, key, value)

        if params_dict is not None:
            for key, value in params_dict.items():
                if key in self.current_params.keys():
                    setattr(self, key, value)



    def reset_params(self):
        # Reset to default parameters
        self.current_params = dict(self.DEFAULT_PARAMS)
        for key, value in self.current_params.items():
            setattr(self, key, value)

    def update_params(self, params_dict=None, print_params=False, **kwargs):
        # Update parameters with provided kwargs
        if params_dict is not None:
            for key, value in params_dict.items():
                if key in self.current_params.keys():
                    setattr(self, key, value)
        self.current_params.update(kwargs)
        for key, value in kwargs.items():
            setattr(self, key, value)

            # Feedback on or off based on scan mode
        if self.Scan_mode == 'Constant Height':
            self.nano_control.ZController.OnOffSet(False)
        elif self.Scan_mode == 'Constant Current':
            self.nano_control.ZController.OnOffSet(True)

        self.nano_control.ZController.GainSet(self.Scan_proportional_gain*1e-9, self.Scan_time_constant)  # Convert nm to m
        self.nano_control.Bias.Set(self.Scan_bias)
        self.nano_control.ZController.SetpntSet(self.Scan_current*1e-9)  # Convert nA to A
        self.nano_control.Scan.SpeedSet(fwd_speed=self.Scan_speed*1e-9,
                           bwd_speed=self.Scan_speed*1e-9)  # Convert nm/s to m/s
        if print_params:
            self.print_params()

 

    def print_params(self):
        print("ScanModule parameters:")
        for key, value in self.current_params.items():
            getattr(self, key, value)
            print(f"{key}: {getattr(self, key)}")

    def perform_single_scan(self):

        self.nano_control.ZController.OnOffSet(True)

        # Set scan parameters (bias, current, speed)
        self.nano_control.Bias.Set(self.Scan_bias)
        self.nano_control.ZController.SetpntSet(self.Scan_current*1e-9)  # Convert nA to A
        self.nano_control.Scan.SpeedSet(fwd_speed=self.Scan_speed*1e-9,
                           bwd_speed=self.Scan_speed*1e-9)  # Convert nm/s to m/s
                
        # Set scan frame and move to start position
        self.nano_control.Scan.FrameSet(self.Scan_center_x*1e-9, self.Scan_center_y*1e-9,
                           self.Scan_size_w*1e-9, self.Scan_size_h*1e-9, self.Scan_angle)
        self.nano_control.FolMe.XYPosSet((self.Scan_center_x - self.Scan_size_w/2)*1e-9,
                            (self.Scan_center_y + self.Scan_size_h/2)*1e-9, Wait_end_of_move=True)

        print("Waiting for 1 seconds...")
        time.sleep(1)  # Waits for 1 seconds to make the tip stable

        # Feedback on or off based on scan mode
        if self.Scan_mode == 'Constant Height':
            self.nano_control.ZController.OnOffSet(False)
        elif self.Scan_mode == 'Constant Current':
            self.nano_control.ZController.OnOffSet(True)
            
            
        self.nano_control.Scan.BufferSet(pixels=self.Scan_pixels)



        # Start scan
        #self.nano_control.Scan.PropsSet(continuous_scan=0, bouncy_scan=0,
        #                   autosave=1, series_name=self.Scan_save_name, comment="")
        self.nano_control.Scan.Action('start', scan_direction=self.Scan_direction)
        self.nano_control.Scan.WaitEndOfScan()
        print(f"Scan completed and saved with the name {self.Scan_save_name}.")
        self.nano_control.ZController.OnOffSet(True)

    def get_scan_img(self, channel=30, direction=1):
        '''get scanning image from nanonis controller, direction: 1 for forward, 0 for backward'''
        # Analyze scanning results
        if self.Scan_mode == 'Constant Current':
            print("Show height z image under constant current mode")
            img = self.nano_control.Scan.FrameDataGrab(channel, direction)[1]
            plt.imshow(img)
        elif self.Scan_mode == 'Constant Height':
            print("Show current image under constant height mode")
            channel=0
            img = self.nano_control.Scan.FrameDataGrab(channel, direction)[1]
            plt.imshow(img)
        return img
    
    def save_scan_info(self, channel=30, direction=1, save_name='scan_info.pkl'):
        '''get scanning image from nanonis controller, direction: 1 for forward, 0 for backward'''
        # Analyze scanning results
        if self.Scan_mode == 'Constant Current':
            print("Show height z image under constant current mode")
            img = self.nano_control.Scan.FrameDataGrab(channel, direction)[1]
            plt.imshow(img)
        elif self.Scan_mode == 'Constant Height':
            print("Show current image under constant height mode")
            channel=0
            img = self.nano_control.Scan.FrameDataGrab(channel, direction)[1]
            plt.imshow(img)

        with open(save_name, 'wb') as f:
            pickle.dump({'img': img, 'Scan_center_x': self.Scan_center_x, 'Scan_center_y': self.Scan_center_y, 'Scan_size_w': self.Scan_size_w, 'Scan_size_h': self.Scan_size_h, 'Scan_angle': self.Scan_angle}, f)
   

    def detect_molecules(self, channel=0, direction=1, mol_area_limit=[1.0, 3.5], pixels=256, from_points=True, gradient=True, plot_img=True):
        '''dectect molecule based on size or distance in a scanning image'''
        img_large = self.get_scan_img(channel=channel, direction=direction)
        img_large = numpy_f4_to_grayscale(img_large)
        img_large_prop=mol_property(img_large, pixels=pixels, offset_x_nm= self.Scan_center_x, offset_y_nm=(self.Scan_center_y + self.Scan_size_h/2), len_nm=self.Scan_size_w)
        # img_prop.detect_contours()
        img_large_prop.center_points_from_contour(mol_area_limit=mol_area_limit, mol_circularity_limit=[0.001, 1.6], gradient=gradient)
        
        if from_points:
            mol_candidates_obs=img_large_prop.selected_points_from_contours # nm
        
        mol_candidates=img_large_prop.detect_mols_center_from_contours

        if plot_img:
            plt.show()
    
        mol_obs=[mol for mol in mol_candidates_obs if mol not in mol_candidates]
        self.img_prop=img_large_prop
        print('selective ***** points:', mol_candidates)
        print('detected obstacles ***** points:', mol_obs)
        print('total detected points:', mol_candidates_obs)
            

        return mol_candidates, mol_obs, mol_candidates_obs


    def detect_molecules_from_blobs(self, channel=0, direction=1, mol_area_limit=[1.0, 3.5], pixels=256, plot_img=True):
        '''dectect molecule based on size or distance in a scanning image'''
        img_large = self.get_scan_img(channel=channel, direction=direction)
        img_large = numpy_f4_to_grayscale(img_large)
        img_large_prop=mol_property(img_large, pixels=pixels, offset_x_nm= self.Scan_center_x, offset_y_nm=(self.Scan_center_y + self.Scan_size_h/2), len_nm=self.Scan_size_w)
        # img_prop.detect_contours()
        img_large_prop.detect_blobs(mol_area_limit=mol_area_limit)
        
      
        mol_candidates_obs=img_large_prop.dark_points_nm+img_large_prop.light_points_nm # nm
        
        mol_candidates=img_large_prop.dark_points_nm_selected+img_large_prop.light_points_nm_selected

        if plot_img:
            plt.show()
    
        mol_obs=[mol for mol in mol_candidates_obs if mol not in mol_candidates]
        self.img_prop=img_large_prop
        print('selective ***** points:', mol_candidates)
        print('detected obstacles ***** points:', mol_obs)
        print('total detected points:', mol_candidates_obs)
            

        return mol_candidates, mol_obs, mol_candidates_obs


    def detect_tip_condition(self, good_classifier, co_classifier, channel=30, direction=1):
        '''dectect tip condition based on scanning image, return True for good tip, False for bad tip'''
        img=self.get_scan_img(channel=channel, direction=direction)
        img=numpy_f4_to_grayscale(img)
        img=cv2.resize(img, (256, 256), interpolation = cv2.INTER_AREA) 
        img_input=torch.tensor(img).unsqueeze(0).unsqueeze(0).float()



        # Check good or bad tip
        
        pred_label=good_classifier.model_predict(img_input)
        if np.argmax(pred_label.detach().numpy())== 0:
            print('Predicted: Good Metal Tip')
            good_tip=True
        else:
            print('Predicted: Bad Metal Tip')
            good_tip=False

        # check CO tip or metal tip

        pred_label=co_classifier.model_predict(img_input)
        if np.argmax(pred_label.detach().numpy())== 0:
            print('Predicted: CO tip')
            metal_or_co_tip='CO Tip'
        else:
            print('Predicted: metal Tip')
            metal_or_co_tip='Metal Tip'
        return good_tip, metal_or_co_tip
    
    def perform_multi_scan(self, plot_scan_points=True):
        # seperate the approach area into small scanning regions
        num_grid_x=int((self.Scan_area[1]-self.Scan_area[0])/self.Scan_size_w)
        num_grid_y=int((self.Scan_area[3]-self.Scan_area[2])/self.Scan_size_h)




        for i in tqdm(range(num_grid_x)):
            for j in range(num_grid_y):
                # when scanning from top to bottom, even rows scan downwards, odd rows scan upwards, it can reduce the moving distance of tip
                if i%2==0:
                    self.Scan_center_x=self.Scan_area[0]+self.Scan_size_w/2+i*self.Scan_size_w          # center x position
                    self.Scan_center_y=self.Scan_area[3]-self.Scan_size_h/2-j*self.Scan_size_h          # center y position
                else:
                    self.Scan_center_x=self.Scan_area[0]+self.Scan_size_w/2+i*self.Scan_size_w          # center x position
                    self.Scan_center_y=self.Scan_area[2]+self.Scan_size_h/2+j*self.Scan_size_h          # center y position
                print('scanning regions', i, j, self.Scan_center_x, self.Scan_center_y, self.Scan_size_w, self.Scan_size_h)
                self.update_params(Scan_center_x=self.Scan_center_x, Scan_center_y=self.Scan_center_y)
                if plot_scan_points:
                    plt.scatter(self.Scan_center_x, self.Scan_center_y, c='r')


                self.perform_single_scan()

   
        if plot_scan_points:
            plt.xlim(self.Scan_area[0], self.Scan_area[1])
            plt.ylim(self.Scan_area[2], self.Scan_area[3])