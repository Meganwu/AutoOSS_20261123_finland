#! /usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Nian Wu
# Date: 2025-12-03
# Description: Module for scanning task with Nanonis controller

import sys
import os
import time
from ast import literal_eval
from AutoOSS.img_modules.img_global_prop import img_global_property
import numpy as np
import matplotlib.pyplot as plt

from AutoOSS.img_modules.img_attrib import mol_property
from AutoOSS.utils.extract_img_from_sxm import extract_scan_from_sxm, numpy_f4_to_grayscale
from AutoOSS.nanonisTCP.nanonisController import nanonisController
from tqdm import tqdm
import pickle
import cv2
import torch
from AutoOSS.action_modules.default_action_params import scan_params
from AutoOSS.action_modules.action_utils import get_action_params




class ScanModule(nanonisController):

    # Default parameters (class-level constant)
    DEFAULT_PARAMS = {
        "Scan_area": [-30, 30, -30, 30],         # manipulate region (X_start, X_end, Y_start, Y_end) in nm
        "Scan_center_x": 0,                      # (X_center) in nm
        "Scan_center_y": 0,                      # (Y_center) in nm
        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_size_h": 20,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees
        "Scan_pixels": 256,                     # Number of pixels in scan image
        "Scan_speed": 7.3,                      # Scan speed in nm/s
        "Scan_bias": 1.0,                      # Sample bias in V
        "Scan_current": 0.002,                    # Tunneling current setpoint in nA

        "Scan_c_height_ref_pos": None,                    # Scan reference point in nm (used in Constant Height mode)
        "Scan_c_height_ref_bias": None,                    # Scan reference bias (used in Constant Height mode)
        "Scan_c_height_ref_current": None,                    # Scan reference current (used in Constant Height mode)
        "Scan_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'

        "Scan_movetip_liftup": False,                    # default: False, whether to lift up the tip when changing bias or current 
        "Scan_movetip_bias": None,                    # default: None, Scan bias in V ), avoid collision or impact on the surface when changing tip position
        "Scan_movetip_current": None,                    # default: None, Scan current (or lower) in nA 
        "Scan_movetip_liftup_height": 5,                    # default: 5 in nm, the height of liftup to avoid collision or impact on the surface when changing bias, current and reference point.
        

        "Scan_height": 0.1,                    # Scan height in nmreferred to the reference height (used in Constant Height mode)

        "Scan_direction": "down",              # Scan direction: 'up' or 'down'
        "Scan_proportional_gain": None,        # Scan P gain proportional nm, default: 0.0012
        "Scan_time_constant": None,           # Scan time constant in s, default: 0.0001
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



    def get_params(self, action, params=None, **kwargs):
        # Defaults of the action from scan_params (default_action_params.py), updated with params and kwargs
        return get_action_params(scan_params, action, params, **kwargs)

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
            # self.nano_control.ZController.OnOffSet(False)
            pass
        elif self.Scan_mode == 'Constant Current':
            self.nano_control.ZController.OnOffSet(True)
            self.nano_control.ZController.SetpntSet(self.Scan_current*1e-9)  # Convert nA to A

        if self.Scan_proportional_gain is None or (self.Scan_time_constant is None):
            pass
        else:
            self.nano_control.ZController.GainSet(self.Scan_proportional_gain*1e-9, self.Scan_time_constant)  # Convert nm to m
        self.nano_control.Bias.Set(self.Scan_bias)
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

        # Set scan parameters (bias, current, speed)

        self.nano_control.ZController.OnOffSet(True)

        self.nano_control.Bias.Set(self.Scan_bias)
        self.nano_control.ZController.SetpntSet(self.Scan_current*1e-9)  # Convert nA to A

        self.nano_control.Scan.SpeedSet(fwd_speed=self.Scan_speed*1e-9,
                        bwd_speed=self.Scan_speed*1e-9)  # Convert nm/s to m/s
                
        # Set scan frame and move to start position
        self.nano_control.Scan.FrameSet(self.Scan_center_x*1e-9, self.Scan_center_y*1e-9,
                        self.Scan_size_w*1e-9, self.Scan_size_h*1e-9, self.Scan_angle)
        self.nano_control.FolMe.XYPosSet((self.Scan_center_x - self.Scan_size_w/2)*1e-9,
                            (self.Scan_center_y + self.Scan_size_h/2)*1e-9, Wait_end_of_move=True)

        # print("Waiting for 1 seconds...")
        time.sleep(1)  # Waits for 1 seconds to make the tip stable

        # Feedback on or off based on scan mode

        if self.Scan_mode == 'Constant Current':
            self.nano_control.ZController.OnOffSet(True)
            # Set scan parameters (bias, current, speed)


        elif self.Scan_mode == 'Constant Height':
  
            start_z=self.set_new_ref_point_height()

            z_value=start_z - self.Scan_height*1e-9
            self.nano_control.ZController.ZPosSet(z_value)
            self.nano_control.Bias.Set(self.Scan_bias)
       
        self.nano_control.Scan.BufferSet(pixels=self.Scan_pixels)


        # Start scan
        #self.nano_control.Scan.PropsSet(continuous_scan=0, bouncy_scan=0,
        #                   autosave=1, series_name=self.Scan_save_name, comment="")
        self.nano_control.Scan.Action('start', scan_direction=self.Scan_direction)
        self.nano_control.Scan.WaitEndOfScan()
        print(f"Scan completed and saved with the name {self.Scan_save_name}.")
        self.nano_control.ZController.OnOffSet(True)
        self.nano_control.Bias.Set(self.Scan_bias)
        self.nano_control.ZController.SetpntSet(self.Scan_current*1e-9)  # Convert nA to A


    
    def set_new_ref_point_height(self, ref_point=None, params=None, **kwargs):
        '''
        Parameters:
        safe height (nm):  the height of liftup to avoid collision or impact on the surface when changing bias, current and reference point.
        adjust_ref_height (nm):  the height to adjust the reference point.
        params from 
        '''

        p = self.get_params('ref_point', params, **kwargs)
        adjust_ref_height, safe_height = p['adjust_ref_height'], p['safe_height']

        self.nano_control.ZController.OnOffSet(False)
        time.sleep(0.5)
        start_z=self.nano_control.ZController.ZPosGet()
        print('first start_z:', start_z)
        self.nano_control.ZController.ZPosSet(start_z+safe_height*1e-9)
        time.sleep(0.5)
        print('second z:', self.nano_control.ZController.ZPosGet())


        if self.Scan_c_height_ref_bias is None:
            self.Scan_c_height_ref_bias=self.Scan_bias
        if self.Scan_c_height_ref_current is None:
            self.Scan_c_height_ref_current=self.Scan_current
        self.nano_control.ZController.SetpntSet(self.Scan_c_height_ref_current*1e-9)  # Convert nA to A
        self.nano_control.Bias.Set(self.Scan_c_height_ref_bias)

        if ref_point is not None:
            self.Scan_c_height_ref_pos=ref_point
        self.nano_control.FolMe.XYPosSet(self.Scan_c_height_ref_pos[0]*1e-9, self.Scan_c_height_ref_pos[1]*1e-9, Wait_end_of_move=True)

        time.sleep(0.5)  # Waits for 2 seconds to make the tip stable

        self.nano_control.ZController.OnOffSet(True)
        time.sleep(0.5)

        self.nano_control.ZController.OnOffSet(False)
        time.sleep(0.5)
        start_z=self.nano_control.ZController.ZPosGet() 
        print('second start_z:', start_z)
        time.sleep(0.5)
        if adjust_ref_height is not None:  # majorly for pulse or movement, not for scanning
            start_z=start_z - adjust_ref_height*1e-9
            self.nano_control.ZController.ZPosSet(start_z)
            time.sleep(0.5)
            print('final start_z:', self.nano_control.ZController.ZPosGet())
        return start_z

    def get_scan_img(self, channel=30, direction=1, gray_scale=False):
        '''get scanning image from nanonis controller, direction: 1 for forward, 0 for backward'''
        # Analyze scanning results
        if self.Scan_mode == 'Constant Current':
            # print("Show height z image under constant current mode")
            img = self.nano_control.Scan.FrameDataGrab(channel, direction)[1]
            if gray_scale:
                img = numpy_f4_to_grayscale(img)
            plt.imshow(img, extent=[self.Scan_center_x-self.Scan_size_w/2, self.Scan_center_x+self.Scan_size_w/2, self.Scan_center_y-self.Scan_size_h/2, self.Scan_center_y+self.Scan_size_h/2])
        elif self.Scan_mode == 'Constant Height':
            # print("Show current image under constant height mode")
            channel=0
            img = self.nano_control.Scan.FrameDataGrab(channel, direction)[1]
            if gray_scale:
                img = numpy_f4_to_grayscale(img)
            plt.imshow(img, extent=[self.Scan_center_x-self.Scan_size_w/2, self.Scan_center_x+self.Scan_size_w/2, self.Scan_center_y-self.Scan_size_h/2, self.Scan_center_y+self.Scan_size_h/2])
        return img
    
    def save_scan_info(self, channel=30, direction=1, save_name='scan_info.pkl'):
        '''get scanning image from nanonis controller, direction: 1 for forward, 0 for backward'''
        # Analyze scanning results
        if self.Scan_mode == 'Constant Current':
            # print("Show height z image under constant current mode")
            img = self.nano_control.Scan.FrameDataGrab(channel, direction)[1]
            plt.imshow(img, extent=[self.Scan_center_x-self.Scan_size_w/2, self.Scan_center_x+self.Scan_size_w/2, self.Scan_center_y-self.Scan_size_h/2, self.Scan_center_y+self.Scan_size_h/2])
        elif self.Scan_mode == 'Constant Height':
            # print("Show current image under constant height mode")
            channel=0
            img = self.nano_control.Scan.FrameDataGrab(channel, direction)[1]
            plt.imshow(img)

        with open(save_name, 'wb') as f:
            pickle.dump({'img': img, 'Scan_center_x': self.Scan_center_x, 'Scan_center_y': self.Scan_center_y, 'Scan_size_w': self.Scan_size_w, 'Scan_size_h': self.Scan_size_h, 'Scan_angle': self.Scan_angle}, f)


    def detect_img_global_properties(self, params=None, **kwargs):
        '''detect image global properties from scanning image'''
        p = self.get_params('global_properties', params, **kwargs)
        channel, direction, plot_img = p['channel'], p['direction'], p['plot_img']

        img = self.get_scan_img(channel=channel, direction=direction)      # raw heights in m, needed for the terrace heights
        img_global_prop=img_global_property(img, scan_center_x= self.Scan_center_x, scan_center_y=self.Scan_center_y, scan_size_w=self.Scan_size_w, scan_size_h=self.Scan_size_h, scan_angle=self.Scan_angle)
        metrics=img_global_prop.analyze(min_area=p['min_area'], max_area=p['max_area'], streak_rows=p['streak_rows'], min_terrace_area=p['min_terrace_area'])
        if plot_img:
            plt.show()
        self.img_global_prop=img_global_prop
        print('image global properties:', metrics)
        return metrics

    def detect_molecules_from_contours(self, params=None, **kwargs):
        '''dectect molecule based on size or distance in a scanning image'''
        p = self.get_params('contours', params, **kwargs)
        channel, direction, mode, mol_area_limit = p['channel'], p['direction'], p['mode'], p['mol_area_limit']
        from_points, gradient, plot_img = p['from_points'], p['gradient'], p['plot_img']

        img_large = self.get_scan_img(channel=channel, direction=direction, gray_scale=True)
        img_large_prop=mol_property(img_large, scan_center_x= self.Scan_center_x, scan_center_y=self.Scan_center_y, scan_size_w=self.Scan_size_w, scan_size_h=self.Scan_size_h, scan_angle=self.Scan_angle)
        # img_prop.detect_contours()
        img_large_prop.center_points_from_contour(mol_area_limit=mol_area_limit, mol_circularity_limit=p['mol_circularity_limit'], mode=mode, gradient=gradient)
        
        if from_points:
            mol_candidates_obs=img_large_prop.selected_points_from_contours # nm
        
        mol_candidates=img_large_prop.detect_mols_center_from_contours

        if plot_img:
            plt.show()
    
        mol_obs=[mol for mol in mol_candidates_obs if mol not in mol_candidates]
        self.img_mol_prop=img_large_prop
        print('selective ***** points:', mol_candidates)
        print('detected obstacles ***** points:', mol_obs)
        print('total detected points:', mol_candidates_obs)
            

        return mol_candidates, mol_obs, mol_candidates_obs
    


    def detect_molecules_from_blobs(self, params=None, **kwargs):
        '''dectect molecule based on size or distance in a scanning image'''
        p = self.get_params('blobs', params, **kwargs)
        channel, direction, mol_area_limit, filter_by_color = p['channel'], p['direction'], p['mol_area_limit'], p['filter_by_color']
        plot_img = p['plot_img']

        img_large = self.get_scan_img(channel=channel, direction=direction)
        img_large = numpy_f4_to_grayscale(img_large)
        img_large_prop=mol_property(img_large, scan_center_x= self.Scan_center_x, scan_center_y=self.Scan_center_y, scan_size_w=self.Scan_size_w, scan_size_h=self.Scan_size_h, scan_angle=self.Scan_angle)
        # img_prop.detect_contours()
        img_large_prop.detect_blobs_large_img(mol_area_limit=mol_area_limit, filter_by_color=filter_by_color)
        
      
        mol_candidates_obs=img_large_prop.points_nm # nm
        
        mol_candidates=img_large_prop.points_nm_selected

        if plot_img:
            plt.show()
    
        mol_obs=[mol for mol in mol_candidates_obs if mol not in mol_candidates]
        self.img_mol_prop=img_large_prop
        print('selective ***** points:', mol_candidates)
        print('detected obstacles ***** points:', mol_obs)
        print('total detected points:', mol_candidates_obs)
            

        return mol_candidates, mol_obs, mol_candidates_obs


    def detect_tip_condition(self, good_classifier, co_classifier, channel=30, direction=1):
        '''dectect tip condition based on scanning image, return True for good tip, False for bad tip'''
        img=self.get_scan_img(channel=channel, direction=direction, gray_scale=True)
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