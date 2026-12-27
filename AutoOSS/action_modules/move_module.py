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
from AutoOSS.action_modules.default_action_params import move_params
from AutoOSS.action_modules.action_utils import get_action_params

class MoveModule(nanonisController):

    # Default parameters (class-level constant)
    DEFAULT_PARAMS = {
        "Move_tip_start_x": None,                      # (X_center) in nm
        "Move_tip_start_y": None,                      # (Y_center) in nm
        "Move_tip_end_x": None,                       # Reference point position x in nm during the movement
        "Move_tip_end_y": None,                       # Reference point position y in nm during the movement
        "Move_ref_point_x": None,                       # Tip position x refered to fix point in nm during the movement
        "Move_ref_point_y": None,                       # Tip position y refered to fix point in nm during the movement
        "Move_ref_dist_x": 4,                        # Tip position x distance refered to fix point in nm during the movement
        "Move_ref_dist_y": 4,                        # Tip position y distance refered to fix point in nm during the movement
        "Move_ref_dist_angle": 45,                        # Tip position angle refered to fix point in degrees during the movement
        "Move_speed": 1.2,                      # Move speed in nm/s
        # "Move_scan_speed": 500,                 # Scan speed in nm/s
        "Move_bias": 1.0,                      # Sample bias in V
        "Move_current": 0.002,                    # Tunneling current setpoint in nA
        "Move_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Move_scan_current": 0.0007,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_scan_bias": 0.1,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_drop_current": 0.0004,              # current to drop a molecule to after move in nA (used in Constant Current mode)
        "Move_c_height_ref_pos": None,       # reference point position in nm (used in Constant Height mode)
        "Move_c_height_ref_current": None,       # reference point tunneling current in nA (used in Constant Height mode)
        "Move_c_height_ref_bias": None,       # reference point sample bias in V (used in Constant Height mode)
        "Move_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Move_change_calibration": True,       # Whether to change calibration before move, considering current setpoint is above 10^9 during moving
        "Move_from_ref": True,                      # Design move positions from reference point
        "Move_save_name": "SPM_Move_",  # Series name for saving scans
        "Move_info": "Params detail: Move_tip_start_x (y): nm, Move_tip_end_x (y): nm, Move_ref_point_x (y): nm, Move_ref_dist_x (y): nm, Move_ref_dist_angle: degrees, Move_speed: nm/s, Move_scan_speed: nm/s, Move_bias: V, Move_current: nA, Move_drop_current: nA, Move_height: nm, Move_mode: 'Constant Current' or 'Constant Height'",  # Info string for saving scans


    }

    def __init__(self, nano_control: nanonisController, params_dict=None, *args, **kwargs):
        super().__init__()

        self.nano_control=nano_control


        # Start from default params
        
        tip_pos_x, tip_pos_y = self.nano_control.FolMe.XYPosGet(Wait_for_newest_data=True)[0]*1e9, self.nano_control.FolMe.XYPosGet(Wait_for_newest_data=True)[1]*1e9  # convert m to nm

        
        self.DEFAULT_PARAMS['Move_ref_point_x'], self.DEFAULT_PARAMS['Move_ref_point_y'] = tip_pos_x, tip_pos_y
        if self.DEFAULT_PARAMS['Move_from_ref']:
            self.DEFAULT_PARAMS['Move_tip_start_x'] = self.DEFAULT_PARAMS['Move_ref_point_x']-self.DEFAULT_PARAMS['Move_ref_dist_x']*np.cos(np.deg2rad(self.DEFAULT_PARAMS['Move_ref_dist_angle'])) 
            self.DEFAULT_PARAMS['Move_tip_start_y'] = self.DEFAULT_PARAMS['Move_ref_point_y']-self.DEFAULT_PARAMS['Move_ref_dist_y']*np.sin(np.deg2rad(self.DEFAULT_PARAMS['Move_ref_dist_angle']))
            self.DEFAULT_PARAMS['Move_tip_end_x'] = self.DEFAULT_PARAMS['Move_ref_point_x']+self.DEFAULT_PARAMS['Move_ref_dist_x']*np.cos(np.deg2rad(self.DEFAULT_PARAMS['Move_ref_dist_angle']))
            self.DEFAULT_PARAMS['Move_tip_end_y'] = self.DEFAULT_PARAMS['Move_ref_point_y']+self.DEFAULT_PARAMS['Move_ref_dist_y']*np.sin(np.deg2rad(self.DEFAULT_PARAMS['Move_ref_dist_angle']))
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
        # Defaults of the action from move_params (default_action_params.py), updated with params and kwargs
        return get_action_params(move_params, action, params, **kwargs)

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

        

    def set_move_tip_positions(self):
        # Set dissociation tip position
        if self.Move_from_ref:
            self.Move_tip_start_x = self.Move_ref_point_x - self.Move_ref_dist_x * np.cos(np.deg2rad(self.Move_ref_dist_angle)) 
            self.Move_tip_start_y = self.Move_ref_point_y - self.Move_ref_dist_y * np.sin(np.deg2rad(self.Move_ref_dist_angle))
            self.Move_tip_end_x = self.Move_ref_point_x + self.Move_ref_dist_x * np.cos(np.deg2rad(self.Move_ref_dist_angle)) 
            self.Move_tip_end_y = self.Move_ref_point_y + self.Move_ref_dist_y * np.sin(np.deg2rad(self.Move_ref_dist_angle))
        print(f"Movement tip from ({self.Move_tip_start_x}, {self.Move_tip_start_y}) nm to ({self.Move_tip_end_x}, {self.Move_tip_end_y}) nm")




    
    def perform_single_move(self, move_path=None, params=None, **kwargs):
        p = self.get_params('single_move', params, **kwargs)
        drop_mol, plot_signal = p['drop_mol'], p['plot_signal']

        # Perform a single dissipation measurement
        # Move tip to dissociation position

        self.nano_control.ZController.OnOffSet(True)
        self.set_move_tip_positions()
        self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False)
        self.nano_control.FolMe.XYPosSet(self.Move_tip_start_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)


        

        if self.Move_mode == 'Constant Height':
            start_z=self.nano_control.ZController.ZPosGet()          # obtain current z position, in meter
            self.nano_control.ZController.OnOffSet(False)
            self.nano_control.Bias.Set(self.Move_bias)

            z_value=start_z-self.Move_height*1e-9
            self.nano_control.ZController.ZPosSet(z_value)

        elif self.Move_mode == 'Constant Current':
            self.nano_control.ZController.OnOffSet(True)
            self.nano_control.Bias.Set(self.Move_bias)
            self.nano_control.ZController.SetpntSet(self.Move_current*1e-9)

        self.print_params()

        self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, True)

        if move_path is None:
            self.nano_control.FolMe.XYPosSet(self.Move_tip_end_x*1e-9, self.Move_tip_end_y*1e-9, Wait_end_of_move=True)
            channel_indexes, data = self.nano_control.TipRec.DataGet()
            self.nano_control.TipRec.DataSave('move_%s' % self.Move_save_name, False)
            if plot_signal:
                fig, axs = plt.subplots(figsize=(5, 5))
                plt.plot([i for i in range(len(data[0]))], data[0])
                plt.title(f'Move Signal')
                plt.xlabel('Data Point Index')
                plt.ylabel('Data Value')
                plt.show()


        else:
            for move_point_id, move_point in enumerate(move_path):   
                if move_point_id>0:         
                    move_tip_end_x, move_tip_end_y = move_path[move_point_id][0], move_path[move_point_id][1]
                    self.nano_control.FolMe.XYPosSet(move_tip_end_x*1e-9, move_tip_end_y*1e-9, Wait_end_of_move=True)

                    channel_indexes, data = self.nano_control.TipRec.DataGet()
                    self.nano_control.TipRec.DataSave('move_%s_%s' % (self.Move_save_name, move_point_id), False)
                    if plot_signal:
                        fig, axs = plt.subplots(figsize=(5, 5))
                        plt.plot([i for i in range(len(data[0]))], data[0])
                        plt.title(f'Move Signal {move_point_id + 1}')
                        plt.xlabel('Data Point Index')
                        plt.ylabel('Data Value')
                        plt.show()
            
        
        if drop_mol:
            self.drop_mol(mode='loose')

        self.nano_control.ZController.SetpntSet(self.Move_scan_current*1e-9)
        self.nano_control.Bias.Set(self.Move_scan_bias)
        self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False)
        self.nano_control.ZController.OnOffSet(True)

    def drop_mol(self, params=None, **kwargs):
        p = self.get_params('drop', params, **kwargs)
        mode, drop_height = p['mode'], p['drop_height']

        # Drop molecule at current tip position
        if mode=='loose':
            self.nano_control.ZController.SetpntSet(self.Move_drop_current*1e-9)
            time.sleep(0.5)  # wait for half a second to ensure molecule drop
        elif mode=='tight':
            self.nano_control.ZController.OnOffSet(False)
            
            start_z=self.nano_control.ZController.ZPosGet() 
            z_value=start_z+drop_height*1e-9
            self.nano_control.ZController.ZPosSet(z_value)
            time.sleep(0.5)


    def perform_move_params_height_search(self, params=None, **kwargs):
        '''Search different move heights at different biases. The tip will move from the start point to the end point at different biases and different heights, and the move signal will be recorded.
        parameters:
        move_bias_start: starting bias for the move, in V
        move_bias_step: step size for the bias, in V
        move_bias_num: number of biases to test
        move_height_start: starting height for the move, in nm
        move_height_step: step size for the height, in nm
        move_height_num: number of heights to test
        plot_signal: whether to plot the signal
        plot_show: whether to show the plot
        back_to_ref_height: whether to go back to the reference height
        back_to_ref_diff_y_thres: threshold for the difference in y position when going back to the reference height
        main_nanonis_directory: the directory where Nanonis writes data
        save_name: the name of the file to save the data
        save_folder: the folder to save the data
        warn: whether to show warnings
        '''

        p = self.get_params('height_search', params, **kwargs)
        move_bias_start, move_bias_step, move_bias_num, move_height_start = p['move_bias_start'], p['move_bias_step'], p['move_bias_num'], p['move_height_start']
        move_height_step, move_height_num, plot_signal, plot_show = p['move_height_step'], p['move_height_num'], p['plot_signal'], p['plot_show']
        back_to_ref_height, back_to_ref_diff_y_thres, main_nanonis_directory, save_name = p['back_to_ref_height'], p['back_to_ref_diff_y_thres'], p['main_nanonis_directory'], p['save_name']
        save_folder, warn = p['save_folder'], p['warn']

        if not main_nanonis_directory:
            raise ValueError("main_nanonis_directory: give the folder Nanonis writes to (it differs per PC).")
        
        move_data_all=[]

        
        # color gradient for current signal, from blue to red
        n = move_height_num
        # create gradient colormap
        #colors = plt.cm.get_cmap("coolwarm", n) # old version
        colors = plt.get_cmap("coolwarm", n)
        # convert to list of RGB values
        gradient_colors = colors(np.linspace(0, 1, n))
        dist=np.sqrt((self.Move_tip_end_x - self.Move_tip_start_x)**2 + (self.Move_tip_end_y - self.Move_tip_start_y)**2)

        for bias_id in range(move_bias_num):
            move_bias=move_bias_start+move_bias_step*bias_id
            if (move_bias==0) and warn:
                print('****Skip zero bias, Dangerous, Dangerous, please check what your are doing')
                break

            self.nano_control.ZController.OnOffSet(True)
            self.set_move_tip_positions()
            self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False)
            self.nano_control.FolMe.XYPosSet(self.Move_tip_start_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)  # Select the inital point as reference of height
            if self.Move_from_ref:
                self.nano_control.FolMe.XYPosSet(self.Move_ref_point_x*1e-9, self.Move_ref_point_y*1e-9, Wait_end_of_move=True)  # Select the refer point as the highest reference


            # Select reference of height at the move bias
      
            self.nano_control.Bias.Set(move_bias) 
            time.sleep(1)

            start_z=self.nano_control.ZController.ZPosGet()
  


            if self.Move_change_calibration:
                self.change_calibration(mode='move')

            self.nano_control.ZController.OnOffSet(True)
            self.nano_control.Bias.Set(move_bias) 
            time.sleep(1)
            self.nano_control.ZController.OnOffSet(False)
            self.nano_control.ZController.ZPosSet(start_z) 

            

                    # obtain current z position, in meter
            for height_id in range(move_height_num):  
                if back_to_ref_height:
                    self.nano_control.ZController.ZPosSet(start_z)   # always start from the same height reference point to avoid possible crash due to different height during move with different height setpoint
                    self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False) # back to scan speed to approach the tip start point

                    diff_end_to_start_y=self.Move_tip_end_y-self.Move_tip_start_y
                    diff_end_to_start_y_abs=np.abs(diff_end_to_start_y)

                    if np.abs(diff_end_to_start_y)>back_to_ref_diff_y_thres:
                        self.nano_control.FolMe.XYPosSet(self.Move_tip_end_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)

                    else:
                        self.nano_control.FolMe.XYPosSet(self.Move_tip_end_x*1e-9, (self.Move_tip_end_y+back_to_ref_diff_y_thres)*1e-9, Wait_end_of_move=True)               
                    self.nano_control.FolMe.XYPosSet(self.Move_tip_start_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)     
                move_height=move_height_start+move_height_step*height_id
                
                if (move_height>1.0) and warn:
                    print('*****Dangerous, Dangerous, please check what your are doing, Tip height decreases greater than 1.0 nm')
                    break
               

                self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False) # back to scan speed to approach the tip start point
                # Consider move the tip back to the start point to avoid possible crash

                # nano_control.FolMe.XYPosSet(move_tip_stop_x*1e-9, move_tip_stop_y*1e-9, Wait_end_of_move=True)
                # nano_control.FolMe.XYPosSet(move_tip_stop2_x*1e-9, move_tip_stop2_y*1e-9, Wait_end_of_move=True)        
                
                self.nano_control.FolMe.XYPosSet(self.Move_tip_start_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)
                z_value=start_z-move_height*1e-9
                self.nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point
                print(f'****start move at bias {move_bias} V, height {move_height}, real z {z_value*1e9} nm')  

                self.nano_control.TipRec.BufferClear() # clear buffer of signal before move

                self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, True)     # set move speed


                self.nano_control.FolMe.XYPosSet(self.Move_tip_end_x*1e-9, self.Move_tip_end_y*1e-9, Wait_end_of_move=True)
                channel_indexes, data = self.nano_control.TipRec.DataGet()
                self.nano_control.TipRec.DataSave(f'{save_name}_{move_bias}_{move_height}', False)

                time.sleep(0.8)

                move_data=plot_move_signal(file_path=rf"{main_nanonis_directory}\{save_name}_{move_bias}_{move_height}001.dat")
                if save_folder is not None:
                    shutil.copy(rf"{main_nanonis_directory}\{save_name}_{move_bias}_{move_height}001.dat", rf"{save_folder}\{save_name}_{move_bias}_{move_height}001.dat")
                if plot_signal:
                    plt.plot([dist*i/len(move_data) for i in range(len(move_data))], move_data['Current (A)'], color=gradient_colors[height_id])
                    plt.title(f'{save_name}_{move_bias}_{move_height}')
                move_data_all.append(move_data['Current (A)'].values.tolist())
                if self.evaluate_move_success(move_data_all, signal_mode='Current'):
                    print(f'Successful move detected at bias {move_bias} V height {move_height} nm')
                    plt.plot([dist*i/len(move_data) for i in range(len(move_data))], move_data['Current (A)'], color='green', linewidth=5, label='Successful Move')
                    break

      
            text_pos_y=np.array(move_data_all[-1]).min()+ (np.array(move_data_all[-1]).max()-np.array(move_data_all[-1]).min())/2
            move_dist=np.sqrt((self.Move_tip_end_x - self.Move_tip_start_x)**2 + (self.Move_tip_end_y - self.Move_tip_start_y)**2)
            if plot_signal:
                plt.text(move_dist*0.65, text_pos_y, f'Height {round(move_height, 2)} nm \n (ref: {move_bias} V \n tip on the molecule \n dist: {round(move_dist, 2)} nm)')

                plt.title(f'{save_name}_{move_bias}_{move_height}')
                plt.xlabel('Data Point Index')
                plt.ylabel('Current (A)')
                if plot_show:
                    plt.show()
            

            if self.Move_change_calibration:
                self.change_calibration(mode='scan')
            
            self.drop_mol(mode='tight')

            self.nano_control.ZController.SetpntSet(self.Move_scan_current*1e-9)
            self.nano_control.ZController.OnOffSet(True)
            self.nano_control.Bias.Set(self.Move_scan_bias)
           
    def perform_move_params_current_search(self, params=None, **kwargs):
        '''Search for the optimal move current at different biases or different current setpoints. The tip will move from the start point to the end point at different biases and different current setpoints, and the move signal will be recorded.
        parameters:
        move_bias_start: starting bias for the move, in V
        move_bias_step: step size for the bias, in V
        move_bias_num: number of biases to test
        move_current_start: starting current for the move, in A
        move_current_step: step size for the current, in A
        move_current_num: number of current setpoints to test
        plot_signal: whether to plot the signal
        plot_show: whether to show the plot
        back_to_ref_current: whether to go back to the reference current
        back_to_ref_diff_y_thres: threshold for the difference in y position when going back to the reference current
        main_nanonis_directory: the directory where Nanonis writes data
        save_name: the name of the file to save
        save_folder: the folder where to save the file
        warn: whether to show a warning message'''

        p = self.get_params('current_search', params, **kwargs)
        move_bias_start, move_bias_step, move_bias_num, move_current_start = p['move_bias_start'], p['move_bias_step'], p['move_bias_num'], p['move_current_start']
        move_current_step, move_current_num, plot_signal, plot_show = p['move_current_step'], p['move_current_num'], p['plot_signal'], p['plot_show']
        back_to_ref_current, back_to_ref_diff_y_thres, main_nanonis_directory, save_name = p['back_to_ref_current'], p['back_to_ref_diff_y_thres'], p['main_nanonis_directory'], p['save_name']
        save_folder, warn = p['save_folder'], p['warn']

        if not main_nanonis_directory:
            raise ValueError("main_nanonis_directory: give the folder Nanonis writes to (it differs per PC).")
        
        # color gradient for current signal, from blue to red
        n = move_current_num
        # create gradient colormap
        #colors = plt.cm.get_cmap("coolwarm", n) # old version
        colors = plt.get_cmap("coolwarm", n)
        # convert to list of RGB values
        gradient_colors = colors(np.linspace(0, 1, n))
        dist=np.sqrt((self.Move_tip_end_x - self.Move_tip_start_x)**2 + (self.Move_tip_end_y - self.Move_tip_start_y)**2)

        move_data_all=[]
        for bias_id in range(move_bias_num):
            move_bias=move_bias_start+move_bias_step*bias_id
            if (move_bias==0) and warn:
                print('****Skip zero bias, Dangerous, Dangerous, please check what your are doing')
                break

            self.nano_control.ZController.OnOffSet(True)
            self.set_move_tip_positions()
            self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False)
            self.nano_control.FolMe.XYPosSet(self.Move_tip_start_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)  # Select the inital point as reference of height

            if self.Move_change_calibration:
                self.change_calibration(mode='move')


            # Select reference of height at the move bias

            self.nano_control.Bias.Set(move_bias) 

            

                    # obtain current z position, in meter
            for current_id in range(move_current_num):    

                # always start from the same height reference point to avoid possible crash due to different height during move with different current setpoint  
                if back_to_ref_current:

                    self.nano_control.ZController.SetpntSet(self.Move_scan_current*1e-9)   # update current according to the reference point 
                    self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False) # back to scan speed to approach the tip start point
                    diff_end_to_start_y=self.Move_tip_end_y-self.Move_tip_start_y
                    diff_end_to_start_y_abs=np.abs(diff_end_to_start_y)

                    if np.abs(diff_end_to_start_y)>back_to_ref_diff_y_thres:
                        self.nano_control.FolMe.XYPosSet(self.Move_tip_end_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)

                    else:
                        self.nano_control.FolMe.XYPosSet(self.Move_tip_end_x*1e-9, (self.Move_tip_end_y-back_to_ref_diff_y_thres)*1e-9, Wait_end_of_move=True)               
                    self.nano_control.FolMe.XYPosSet(self.Move_tip_start_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)     

                time.sleep(1) 

                move_current=move_current_start+move_current_step*current_id
                print(f'****start move at bias {move_bias} V, current {move_current}')  

                # if (move_current>100) and warn:
                #     print('*****Dangerous, Dangerous, please check what your are doing, Tip current is than 100 nA')
                #     break
               

                self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False) # back to scan speed to approach the tip start point
                # Consider move the tip back to the start point to avoid possible crash

                # nano_control.FolMe.XYPosSet(move_tip_stop_x*1e-9, move_tip_stop_y*1e-9, Wait_end_of_move=True)
                # nano_control.FolMe.XYPosSet(move_tip_stop2_x*1e-9, move_tip_stop2_y*1e-9, Wait_end_of_move=True)        
                
                self.nano_control.FolMe.XYPosSet(self.Move_tip_start_x*1e-9, self.Move_tip_start_y*1e-9, Wait_end_of_move=True)
  
                self.nano_control.ZController.SetpntSet(move_current*1e-9)   # update current according to the reference point
                time.sleep(1)
                self.nano_control.TipRec.BufferClear() # clear buffer of signal before move

                self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, True)     # set move speed


                self.nano_control.FolMe.XYPosSet(self.Move_tip_end_x*1e-9, self.Move_tip_end_y*1e-9, Wait_end_of_move=True)
                channel_indexes, data = self.nano_control.TipRec.DataGet()
                self.nano_control.TipRec.DataSave(f'{save_name}_{move_bias}_{move_current}', False)

                time.sleep(0.5)

                move_data=plot_move_signal(file_path=rf"{main_nanonis_directory}\{save_name}_{move_bias}_{move_current}001.dat")
  
                if save_folder is not None:
                    shutil.copy(rf"{main_nanonis_directory}\{save_name}_{move_bias}_{move_current}001.dat", rf"{save_folder}\{save_name}_{move_bias}_{move_current}001.dat")
                if plot_signal:
                    # print('******', current_id, dist, len(move_data))
                    plt.title(f'{save_name}_{move_bias}_{move_current}')
                    plt.plot([dist*i/len(move_data) for i in range(len(move_data))], move_data['Z (m)'], color=gradient_colors[bias_id*move_current_num+current_id])
                move_data_all.append(move_data['Z (m)'].values.tolist())
                try:
                    if self.evaluate_move_success(move_data_all, signal_mode='Height'):
                        # print('******', current_id, dist, len(move_data))
                        print(f'Successful move detected at bias {move_bias} V {move_current} nA')
                        plt.plot([dist*i/len(move_data) for i in range(len(move_data))], move_data['Z (m)'], color='green', linewidth=5, label='Successful Move')
                        break
                except:
                    break

                if move_current>100:
                    print('*****Dangerous, Dangerous, please check what your are doing, Tip current is than 100 nA')
                    break


            text_pos_y=np.array(move_data_all[-1]).min()+ (np.array(move_data_all[-1]).max()-np.array(move_data_all[-1]).min())/2
            move_dist=np.sqrt((self.Move_tip_end_x - self.Move_tip_start_x)**2 + (self.Move_tip_end_y - self.Move_tip_start_y)**2)
            if plot_signal:
                # plt.text(len(move_data_all[-1])*0.65, text_pos_y, f'Current {round(move_current, 2)} nA \n Bias {move_bias} V \n  \n dist: {round(move_dist, 2)} nm)')
                plt.text(dist*0.65, text_pos_y, f'Current {round(move_current, 2)} nA \n Bias {move_bias} V \n  \n dist: {round(move_dist, 2)} nm)')
                plt.title(f'{save_name}_{move_bias}_{move_current}')
                plt.xlabel('Distance (nm)')
                plt.ylabel('Z (m)')
                plt.legend()
                if plot_show:
                    plt.show()
            

            if self.Move_change_calibration:
                self.change_calibration(mode='scan')
            
            self.drop_mol(mode='tight')

            self.nano_control.ZController.SetpntSet(self.Move_scan_current*1e-9)
            self.nano_control.ZController.OnOffSet(True)
            self.nano_control.Bias.Set(self.Move_scan_bias)
            return move_current
            #return move_data_all
 
    def evaluate_move_success(self, move_data_all, start_id=3, signal_mode='Height'):
        if len(move_data_all)>start_id:
            if len(move_data_all[-1])==len(move_data_all[-2])==len(move_data_all[-3])==len(move_data_all[-4]):
                signal_diff_now=np.array(move_data_all[-1])-np.array(move_data_all[-2]) 
                signal_diff_prev=np.array(move_data_all[-2])-np.array(move_data_all[-3])
                signal_diff_prev_1=np.array(move_data_all[-3])-np.array(move_data_all[-4])
            else:
                len_min=min(len(move_data_all[-1]), len(move_data_all[-2]), len(move_data_all[-3]), len(move_data_all[-4]))
                signal_diff_now=np.array(move_data_all[-1][:len_min])-np.array(move_data_all[-2][:len_min]) 
                signal_diff_prev=np.array(move_data_all[-2][:len_min])-np.array(move_data_all[-3][:len_min])
                signal_diff_prev_1=np.array(move_data_all[-3][:len_min])-np.array(move_data_all[-4][:len_min])
            print(skew(signal_diff_now), skew(signal_diff_prev), skew(signal_diff_now)-skew(signal_diff_prev))
            # if signal_mode=='Current':
            #     current_detect_1=np.abs(np.array(move_data_all[-1])[-500:-10].mean()-np.array(move_data_all[-1])[10:500].mean()) > (np.array(move_data_all[-1]).max()-np.array(move_data_all[-1]).min())*0.2
            #     current_detect_2=(np.array(move_data_all[-1]).mean()>1e-10)
            #     signal_detect=current_detect_1 and current_detect_2
            
            # elif signal_mode=='Height':
            #     height_detect_1=np.abs(np.array(move_data_all[-1])[-500:-10].mean()-np.array(move_data_all[-1])[10:500].mean()) > (np.array(move_data_all[-1][10:-10]).max()-np.array(move_data_all[-1][10:-10]).min())*0.2
            #     height_detect_2=(np.array(move_data_all[-1]).mean()> -1e-10)
            #     signal_detect=height_detect_1 and height_detect_2
            
            # if signal_detect:
            #     print('Successful move detected (height_detect), break now')
            #     return True

            if  (np.abs(skew(signal_diff_now)-skew(signal_diff_prev))>1.5*np.abs(skew(signal_diff_prev)-skew(signal_diff_prev_1))) and np.abs(skew(signal_diff_now)-skew(signal_diff_prev))> 0.5: 
                print('Successful move detected, break now')
                return True
        else:
            return False
 

        
    

    def generate_move_path(self, start, goal, obstacles, params=None, **kwargs):
        ''' Generate a move path from start to goal avoiding obstacles using RRT, A*, RRT* algorithm.
        start: [x, y] in nm
        goal: [x, y] in nm
        dy_obs: list of dynamic obstacles, each defined as [x, y, radius] in nm
        step_size: the largest length of each step in nm
        max_iter: maximum number of iterations for RRT
        method:  astar_fast, rrt_star, rrt

        Returns:
        final_path: np.array of shape (N, 2), the planned path including start and goal
        '''

        p = self.get_params('path', params, **kwargs)
        step_size, max_iter, grid_size, bound_margin = p['step_size'], p['max_iter'], p['grid_size'], p['bound_margin']
        goal_threshold, goal_bias, rewiring_radius, verbose = p['goal_threshold'], p['goal_bias'], p['rewiring_radius'], p['verbose']
        method, custom_path = p['method'], p['custom_path']

        if method=='rrt':
            path=rrt(start,
                    goal,
                    obstacles,
                    step_size=step_size,
                    max_iter=max_iter,
                    goal_threshold=goal_threshold,
                    bound_margin=bound_margin,
                    goal_bias=goal_bias)
            

        elif method=='astar_fast':
            path=astar_fast(start, goal, obstacles,
                    step_size=step_size,      # max movement per step
                    grid_size=grid_size,      # resolution
                    bound_margin=bound_margin,    # margin around start/goal
                    goal_threshold=goal_threshold  # the distance to goal to stop
                    )
            
        elif method=='rrt_star':

            path=rrt_star(start,
                    goal,
                    obstacles,
                    step_size=step_size,
                    max_iter=max_iter,
                    goal_threshold=goal_threshold,
                    bound_margin=bound_margin,
                    rewiring_radius=rewiring_radius,
                    goal_bias=goal_bias, 
                    verbose=verbose)
        elif method=='direct':
            path=[start, goal]

        elif method=='custom':
            path=custom_path



        final_path=np.array(path)


        return final_path
    

    def shrink_line(all_mols_nm, shrink_dist=1):
        '''
        if the designed pattern at larger size is already constructed, we can shorten the distances among them but keep the same shape, here using right alighment.
        Parameters:
        all_mols_nm: np.array of all molecule positions before shrinking
        shrink_dist: float, the distance to shrink between molecules

        returns:
        shrink_all_mols_nm: np.array of all molecule positions after shrinking
        shrink_design_mols_nm: np.array of designed molecule positions after shrinking
        '''
       
        shrink_all_mols_nm = np.array(all_mols_nm)
        
        shrink_all_mols_nm=np.sort(shrink_all_mols_nm, axis=0)
        anchor=shrink_all_mols_nm[0]
        
        shrink_design_mols_nm=[]
        
        for i in range(0, len(shrink_all_mols_nm)):
            new_x= anchor[0]+i*shrink_dist
            new_y= anchor[1]
            shrink_design_mols_nm.append([new_x, new_y])
            
        shrink_design_mols_nm=np.array(shrink_design_mols_nm)
            
            

            
            
        return shrink_all_mols_nm, shrink_design_mols_nm
    


    def change_calibration(self, params=None, **kwargs):
        """
        Change the calibration parameter safely when the current needs to be above 10^9 (channel 13, default params for scanning).

        Parameters:
        - nano_control: The nano control object to interact with the hardware.
        - channel (int): The channel number for which the calibration is to be changed (default is 13 for scanning and 11 for manipulation).
        - mode (str): The mode of operation, either 'scan' or 'operate' (default is 'operate').
        - change_gain_height (float): The height change to apply (in nm).
        - change_gain_current (float): The current setpoint to apply (in nA). If None, defaults are used based on mode.

        Returns:
        None
        """
        p = self.get_params('calibration', params, **kwargs)
        channel, mode, calib_bias, change_gain_height = p['channel'], p['mode'], p['calib_bias'], p['change_gain_height']
        change_gain_current = p['change_gain_current']

    # Back to manipulate Gain

        self.nano_control.ZController.OnOffSet(False)
        time.sleep(1)
        start_z=self.nano_control.ZController.ZPosGet() 


        z_value=start_z+change_gain_height*1e-9
        self.nano_control.ZController.ZPosSet(z_value)
        time.sleep(1)

        
        if mode=='operate':
            if channel is None:
                channel=11
            self.nano_control.Bias.Set(calib_bias)
            self.nano_control.Current.GainSet(channel)
            self.nano_control.Bias.Set(self.Move_scan_bias)
            self.nano_control.ZController.SetpntSet(change_gain_current*1e-9)
            self.nano_control.ZController.ZPosSet(start_z)           # Back to original height
        
        elif mode=='scan':
            if channel is None:
                channel=13
            self.nano_control.Bias.Set(calib_bias)
            self.nano_control.Current.GainSet(channel)
            self.nano_control.ZController.SetpntSet(self.Move_scan_current*1e-9)
            self.nano_control.Bias.Set(self.Move_scan_bias)
            self.nano_control.FolMe.SpeedSet(self.Move_speed*1e-9, False)

        time.sleep(1)
        
        self.nano_control.ZController.OnOffSet(True)





