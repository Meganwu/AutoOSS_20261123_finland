import numpy as np
from scipy.spatial.distance import cdist
import sys

from AutoOSS.nanonisTCP.nanonisController import nanonisController




class TipModule(nanonisController):

#! /usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Nian Wu
# Date: 2025-11-26
# Description: Module for moving task with Nanonis controller
 
import sys
import os
import time
from ast import literal_eval
import numpy as np
import matplotlib.pyplot as plt
 
from AutoOSS.img_modules.img_attrib import mol_property
from AutoOSS.utils.extract_img_from_sxm import extract_scan_from_sxm, numpy_f4_to_grayscale
from AutoOSS.nanonisTCP.nanonisController import nanonisController
from tqdm import tqdm
 
import time
 
from AutoOSS.action_modules.assem_module.path_planning import astar_fast, rrt_star, rrt
 
from AutoOSS.utils.extract_signal import *
from scipy.stats import skew, kurtosis
import shutil
from AutoOSS.action_modules.scan_utils import scan_region_params_update
import numpy as np
from scipy.spatial.distance import cdist
import sys
 
class TipModule(nanonisController):
 
    # Default parameters (class-level constant)
    DEFAULT_PARAMS = {
        "Tip_pos_x": None,                      # (X_center) in nm
        "Tip_pos_y": None,                      # (Y_center) in nm
        "Tip_bias": 1.0,                       # Bias during forming tip in V
        "Tip_pulse_width": 0.2,                    # Length of pulse in seconds
        "Tip_height_ref_bias": 1.0,                    # the bias in V at the reference height (used in Constant Height mode)
        "Tip_height_ref_current": 0.01,                    # the current in nA at the reference height (used in Constant Height mode)
        "Tip_height": 0.1,                    # Scan height in nmreferred to the reference height (used in Constant Height mode)
 
 
        "Tip_save_name": "SPM_Tip_",  # Series name for saving scans
        "Tip_info": "Params detail: ",  # Additional information for saving scans
 
 
    }
 
    def __init__(self, nano_control: nanonisController, params_dict=None, *args, **kwargs):
        super().__init__()
 
        self.nano_control=nano_control
 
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
        self.nano_control.BiasSpectr.Open()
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
        self.set_move_tip_positions()
        if print_params:
            self.print_params()
 
 
 
    def print_params(self):
        print("MoveModule parameters:")
       
        self.set_move_tip_positions()
       
        for key, value in self.current_params.items():
            getattr(self, key, value)
            print(f"{key}: {getattr(self, key)}")
 
       
 
   
    def perform_single_pulse(self, scan_action, ref_point, tip_height=None, bias_value=1.5, bias_pulse_width=0.2):
 
 
        """
        Perform a single pulse at the specified position.
 
        Parameters:
        - bias_value: The bias voltage for the pulse V.
        - bias_pulse_width: The width of the pulse in seconds.
        - scan_action: The scan action object.
 
        - tip_height: The height of the tip.
       
        """
        param_dict={'Scan_c_height_ref_pos':ref_point, 'Scan_c_height_ref_bias':self.Tip_height_ref_bias, 'Scan_c_height_ref_current':self.Tip_height_ref_current, 'Scan_height':self.Tip_height}
        scan_region_params_update(self.nano_control, scan_action, scan_params_default=param_dict, keep=False)
        if tip_height is not None:
            self.Tip_height=tip_height
        scan_action.set_new_ref_point_height(safe_height=0, adjust_ref_height=self.Tip_height)
        scan_action.nano_control.Bias.Pulse(bias_pulse_width, bias_value,z_hold=0,rel_abs=0,wait_until_done=True)
        self.Tip_pos_x, self.Tip_pos_y = ref_point[0], ref_point[1]
 
 
 
    def tip_form_action_shaper(self, tip_bias=None, tip_height=None, tip_form_z_range: list = [-0.9, -1.2], tip_form_len_nm: float = 30, tip_form_region_candidates: list = [[-32, 132], [-32, 19], [-32, -80], [-32, -215], [-32, -300]]):
        ''' unit: nm'''  
       
        print('start tip forming now')
 
        # tip_form_region_candidates=np.array([[-170, 180.0], [150, 180.0], [-150, -180.0], [150.0, -180]])
 
        tip_form_region_candidates=np.array(tip_form_region_candidates)
        scan_mid_x, scan_mid_y, scan_len_x, scan_len_y, scan_angle = self.nano_control.Scan.FrameGet()
        scan_midtop_x, scan_midtop_y=scan_mid_x*1e9, (scan_mid_y+scan_len_y/2)*1e9  
 
        tip_current_pos=np.array([scan_midtop_x, scan_midtop_y]).reshape(1,-1)
        select_region=np.argmin(cdist(tip_form_region_candidates, tip_current_pos))
 
        tip_form_region_final=tip_form_region_candidates[np.argmin(cdist(tip_form_region_candidates, tip_current_pos))]
        tip_form_ref_x=tip_form_region_final[0]
        tip_form_ref_y=tip_form_region_final[1]
        print('Tip forming region:', tip_form_ref_x, tip_form_ref_y)
 
        # tip_form_x=tip_form_ref_x-tip_form_len_nm/2+tip_form_len_nm*np.random.rand()
        tip_form_x=tip_form_ref_x+tip_form_len_nm*np.random.rand()
        tip_form_y=tip_form_ref_y+tip_form_len_nm*np.random.rand()
        self.Tip_pos_x, self.Tip_pos_y = tip_form_x, tip_form_y
 
        tip_form_x, tip_form_y=float(f'{tip_form_x}e-9'), float(f'{tip_form_y}e-9')

        if tip_height is not None:
            tip_form_z=tip_height
        else:
 
            upper_limit=tip_form_z_range[1]
            lower_limit=tip_form_z_range[0]
            tip_form_z=lower_limit+np.random.rand()*(upper_limit-lower_limit)   
        self.Tip_height=tip_form_z
        tip_form_z=float(f'{tip_form_z}e-9')
        
 
       
        self.nano_control.FolMe.XYPosSet(tip_form_x, tip_form_y, Wait_end_of_move=True)
        if tip_bias is not None:
            self.Tip_bias=tip_bias
        self.nano_control.TipShaper.PropsSet(Tip_lift=self.Tip_height, Bias_lift=self.Tip_bias, Restore_feedback=1)
 
        Switch_off_delay,Change_bias,Bias,Tip_lift,Lift_time_1,Bias_lift,Bias_settling_time,Lift_height,Lift_time_2,End_wait_time,Restore_feedback = nano_control.TipShaper.PropsGet()
 
 
        # print("Tip Lift: %f m" % Tip_lift)
        # print("Lift_time_1: %f s" % Lift_time_1)
        # print("Bias_lift: %f V" % Bias_lift)
        # print("Bias settling time: %f s" % Bias_settling_time)
        # print("Lift_height: %f m" % Lift_height)
 
        self.nano_control.TipShaper.Start(wait_until_finished=1,timeout=30)
       
        return self.Tip_height, self.Tip_bias    
 
 
 
    def tip_form_action_IZ(self, move_height_num=100, test_bias=0.05, retract_height_num=20, interval=0.005, tip_form_len_nm = 10, scan_bias=0.1, wait_time=0.2, save_name=None, change_gain=True, tip_form_region_candidates = [[-100, -100], [100, -100], [100, 100], [-100, 100]]):
        """
        Form the tip by indenting into the surface at specified regions and depths.
 
        Parameters:
        nano_control: The nanonis controller instance.
        move_height_num: The number of height steps for the indentation.
        test_bias: The bias voltage for the indentation test in V.
        retract_height_num: The number of height steps for the retraction.
        interval: The interval between height steps in nm.
        tip_form_len_nm: The length of the square region for tip forming in nm (e.g., 10).
        scan_bias: The bias voltage for scanning in V.
        save_name: The name of the file to save the I-Z curves.
        tip_form_region_candidates: A list of candidate center positions for tip forming in nm (e.g., [[-100, -100], [100, -100], [100, 100], [-100, 100]]).
 
        Returns:
        None
        """
 
        print('start tip forming now')
 
        # tip_form_region_candidates=np.array([[-170, 180.0], [150, 180.0], [-150, -180.0], [150.0, -180]])
 
        tip_form_region_candidates=np.array(tip_form_region_candidates)
        scan_mid_x, scan_mid_y, scan_len_x, scan_len_y, scan_angle = self.nano_control.Scan.FrameGet()
        scan_midtop_x, scan_midtop_y=scan_mid_x*1e9, (scan_mid_y+scan_len_y/2)*1e9  
 
        tip_current_pos=np.array([scan_midtop_x, scan_midtop_y]).reshape(1,-1)
        select_region=np.argmin(cdist(tip_form_region_candidates, tip_current_pos))
 
        tip_form_region_final=tip_form_region_candidates[np.argmin(cdist(tip_form_region_candidates, tip_current_pos))]
        tip_form_ref_x=tip_form_region_final[0]
        tip_form_ref_y=tip_form_region_final[1]
        print('Tip forming region:', tip_form_ref_x, tip_form_ref_y)
 
        # tip_form_x=tip_form_ref_x-tip_form_len_nm/2+tip_form_len_nm*np.random.rand()
        tip_form_x=tip_form_ref_x+tip_form_len_nm*np.random.rand()
        tip_form_y=tip_form_ref_y+tip_form_len_nm*np.random.rand()
        self.Tip_pos_x, self.Tip_pos_y = tip_form_x, tip_form_y
 
        tip_form_x, tip_form_y=float(f'{tip_form_x}e-9'), float(f'{tip_form_y}e-9')
 
        # upper_limit=tip_form_z_range[1]
        # lower_limit=tip_form_z_range[0]
        # tip_form_z=lower_limit+np.random.rand()*(upper_limit-lower_limit)              
        # tip_form_z=float(f'{tip_form_z}e-9')
 
 
 
 
        self.nano_control.FolMe.XYPosSet(tip_form_x, tip_form_y, Wait_end_of_move=True)
        self.nano_control.Bias.Set(test_bias)
 
        self.nano_control.ZController.OnOffSet(False)
 
       
        if change_gain:
            self.change_calibration(self.nano_control, mode='operate')
 
        # start_z=nano_control.ZController.ZPosGet()
       
        # z_value=start_z-tip_form_z
        # nano_control.ZController.ZPosSet(z_value)
 
 
        data_IZ_indent=[]
        data_IZ_retract=[]
                   
        # indent to here to test the move height and current change during move
        start_z=self.nano_control.ZController.ZPosGet()
 
        for height_id in range(retract_height_num):  
       
            z_value=start_z+(height_id*interval*1e-9)
            self.nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point
 
            time.sleep(wait_time)
 
            current_z=self.nano_control.Current.Get()
 
            if current_z<1e-12:
                retract_height_ref=height_id*interval
                break
        if current_z>=1e-12:
            retract_height_ref=0.2
 
        print(f"Retract height reference: {retract_height_ref} nm")
 
        for height_id in range(move_height_num):  
       
            z_value=start_z+(retract_height_ref*1e-9)-(height_id*interval*1e-9)
            self.nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point
 
            time.sleep(wait_time)
 
            current_z=self.nano_control.Current.Get()
            data_IZ_indent.append([z_value, height_id*interval, current_z])
            # print(f"Height: {z_value*1e9:.2f} nm, Current: {current_z*1e9:.2f} nA")
 
 
        # retract tip back to the original height
 
        for height_id in range(move_height_num):  
 
            z_value=start_z+(retract_height_ref*1e-9)-((move_height_num-1-height_id)*interval*1e-9)
            self.nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point
 
            time.sleep(wait_time)
 
            current_z=self.nano_control.Current.Get()
            data_IZ_retract.append([z_value, (move_height_num-1-height_id)*interval, current_z])
            # print(f"Height: {z_value*1e9:.2f} nm, Current: {current_z*1e9:.2f} nA")
 
 
        # Back to scanning mode to test
 
       
        if change_gain:
            self.change_calibration(self.nano_control, mode='recover')
 
        self.nano_control.ZController.OnOffSet(True)
 
        self.nano_control.Bias.Set(scan_bias)
 
        data_IZ_indent=np.array(data_IZ_indent)
        data_IZ_retract=np.array(data_IZ_retract)
 
        plt.plot(data_IZ_indent[:, 0]-start_z, np.log10(data_IZ_indent[:, 2]), label='Indentation')
        plt.plot(data_IZ_retract[:, 0]-start_z, np.log10(data_IZ_retract[:, 2]), label='Retraction')
        plt.xlabel('Height (nm)')      
        plt.ylabel('log10(Current) (A)')
 
        plt.vlines(start_z-start_z, ymin=np.log10(data_IZ_indent[:, 2]).min(), ymax=np.log10(data_IZ_indent[:, 2]).max(), color='gray', linestyle='--', label='Start Z')
        plt.scatter(data_IZ_indent[0, 0]-start_z, np.log10(data_IZ_indent[0, 2]), color='blue', label='Start Point')
        plt.scatter(data_IZ_retract[-1, 0]-start_z, np.log10(data_IZ_retract[-1, 2]), color='orange', label='End Point')
        plt.legend()
        if save_name:
            np.savez(f"{save_name}_form_tip.npz", data_IZ_indent=data_IZ_indent, data_IZ_retract=data_IZ_retract, start_z=start_z)
 
 
        time.sleep(2)
 
        self.nano_control.ZController.OnOffSet(True)
        return data_IZ_indent, data_IZ_retract
 
 
    def change_calibration(self, channel=None, mode='move', offset_7=0.0396, calib_bias=0.0, scan_bias=0.1, scan_current=0.015, change_gain_height=1.8, change_gain_current=0.1):
        """
        Change the calibration parameter safely when the current needs to be above 10^9 (channel 13, default params for scanning).
 
        Parameters:
        - nano_control: The nano control object to interact with the hardware.
        - channel (int): The channel number for which the calibration is to be changed (default is 13 for scanning and 11 for manipulation).
        - mode (str): The mode of operation, either 'scan' or 'move' (default is 'move').
        - offset_7 (float): The offset for channel 7 (default is 0.0396 nA).
        - change_gain_height (float): The height change to apply (in nm).
        - change_gain_current (float): The current setpoint to apply (in nA). If None, defaults are used based on mode.
 
        Returns:
        None
        """
    # Back to manipulate Gain
        bias_now=self.nano_control.Bias.Get()
   
       
 
        self.nano_control.ZController.OnOffSet(False)
        time.sleep(1)
 
       
        start_z=self.nano_control.ZController.ZPosGet()
 
        print(f"Current bias: {bias_now} V, height: {start_z*1e9} nm before changing calibration")
 
 
        z_value=start_z+change_gain_height*1e-9
        self.nano_control.ZController.ZPosSet(z_value)
        time.sleep(1)
 
 
        if mode=='operate':
            if channel is None:
                channel=11
            self.nano_control.Bias.Set(calib_bias)
            time.sleep(1)
            self.nano_control.Current.GainSet(channel)
            self.nano_control.ZController.SetpntSet(change_gain_current*1e-9)
            self.nano_control.Bias.Set(bias_now)
            self.nano_control.ZController.ZPosSet(start_z)           # Back to original height
            calib_factor, calib_offset=self.nano_control.Current.CalibrGet()
            self.nano_control.Current.CalibrSet(calib_factor, offset_7*1e-9)
            time.sleep(1)  
 
            print(f"Current bias: {bias_now} V, height: {self.nano_control.ZController.ZPosGet() *1e9} nm before changing calibration")
       
        elif mode=='recover':
            if channel is None:
                channel=13
            self.nano_control.Bias.Set(calib_bias)
            time.sleep(1)
            self.nano_control.Current.GainSet(channel)
            self.nano_control.ZController.SetpntSet(scan_current*1e-9)
            self.nano_control.Bias.Set(bias_now)
            self.nano_control.ZController.ZPosSet(start_z)           # Back to original height
            time.sleep(1)        
           
            print(f"Current bias: {bias_now} V, height: {self.nano_control.ZController.ZPosGet() *1e9} nm before changing calibration")
 
        elif mode=='scan':
            if channel is None:
                channel=13
            self.nano_control.Bias.Set(calib_bias)
            time.sleep(1)
            self.nano_control.Current.GainSet(channel)
            self.nano_control.ZController.SetpntSet(scan_current*1e-9)
            self.nano_control.Bias.Set(scan_bias)
            self.nano_control.ZController.ZPosSet(start_z)           # Back to original height
            time.sleep(1)
            self.nano_control.ZController.OnOffSet(True)
 
 
 
 
 
 
 
 
 
   
 
 
 
 
 
 
 
 
 
tip_action.perform_single_pulse(scan_action, ref_point=[-254, 209], bias_value=0.5)
 