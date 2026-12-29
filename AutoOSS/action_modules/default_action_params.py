

 
scan_params_super={"Scan_speed": 200,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y":  0,                   # Center y position in nm  
        "Scan_size_w": 200,                       # Scan image size in nm
        "Scan_size_h": 200,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 1.0,                      # Sample bias in V
        "Scan_current": 0.005,                    # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        "Scan_proportional_gain": 0.005,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0001,        # Scan time constant in s
        "Scan_save_name": "before_"
}
 
 
scan_params_large={"Scan_speed": 120,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y": 0,                   # Center y position in nm  
        "Scan_size_w": 30,                       # Scan image size in nm
        "Scan_size_h": 30,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 1.0,                      # Sample bias in V
        "Scan_current": 0.005,                   # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        "Scan_proportional_gain": 0.005,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0001,        # Scan time constant in s
        "Scan_save_name": "before_"
}
 
 
 
 
scan_params_small={"Scan_speed": 60,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y": 0,                   # Center y position in nm  
        "Scan_size_w": 5,                       # Scan image size in nm
        "Scan_size_h": 5,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 1.0,                      # Sample bias in V
        "Scan_current": 0.005,                   # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        "Scan_proportional_gain": 0.005,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0003,        # Scan time constant in s
        "Scan_save_name": "before_"
}
 
 
 
 
 
 
 
 
# scan_params_check_tip={"Scan_speed": 35,                      # Scan speed in nm/s
#                    "Scan_center_x": 0,                   # Center x position in nm
#                    "Scan_center_y": 0,                   # Center y position in nm  
#         "Scan_size_w": 8,                       # Scan image size in nm
#         "Scan_size_h": 8,                       # Scan image size in nm
#         "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
#         "Scan_bias": 0.2,                      # Sample bias in V
#         "Scan_current": 0.01,                   # Tunneling current in nA
#         # "Scan_proportional_gain": 0.0012,        # Scan P gain proportional nm
#         "Scan_time_constant": 0.0003,        # Scan time constant in s
#         "Scan_save_name": "before_"
# }
 
 
 
 
approach_params={
        # Update_approach: retract the tip and move to a new area with the coarse motor
        "update_approach": {
            "motor_group": 1,                       # Motor group
            "retract_freq": 1000,                   # Motor frequency for retracting and X/Y moves in Hz
            "retract_amp": 220,                     # Motor amplitude for retracting and X/Y moves in V
            "retract_moves": [                      # Moves in order: (direction, steps, repeat), direction: X+, X-, Y+, Y-, Z+ (retract), Z- (approach)
                ["Z+", 100, 5],
                ["X+", 1000, 1],
                ["Y+", 1000, 1],
            ],
            "approach_freq": 1000,                  # Motor frequency for approaching in Hz
            "approach_amp": 180,                    # Motor amplitude for approaching in V
            "approach_moves": [["Z-", 50, 2]],      # Moves back towards the surface, same format
            "motor_wait_time": 5,                   # Wait after each move in s
        },
 
        # Auto_approach
        "auto_approach": {
            "setpoint_approach": 0.105,             # Current setpoint during approach in nA
            "p_gain_approach": 0.012,               # Proportional gain during approach in nm
            "setpoint_normal": 0.005,               # Current setpoint after approach in nA
            "p_gain_normal": 0.002,                 # Proportional gain after approach in nm
            "check_interval": 60,                   # Time between status checks in s
            "max_approach_time": 300,               # Stop waiting after this time in s
        },
 
        # Search_approach
        "search_approach": {
            "search_bound": (-300, 300, -300, 300), # Search area (x_min, x_max, y_min, y_max) in nm
            "search_size_w": 200,                   # Grid step in x in nm
            "search_size_h": 200,                   # Grid step in y in nm
            "episode_total": 2,                  # Maximum number of regions to scan, None: all regions
        },
}
 
# used by several modules (functions in action_utils.py)
common_params={
        # change_calibration
        "calibration": {
            "channel": None,                    # Gain index, None: 11 for 'operate', 13 for 'recover' and 'scan'
            "mode": "scan",                     # 'operate', 'recover' or 'scan'
            "offset_7": 0.0396,                 # Current offset for 'operate' in nA
            "calib_bias": 0.0,                  # Bias while the gain is changed in V
            "scan_bias": 0.1,                   # Bias after 'scan' in V
            "scan_current": 0.015,              # Current setpoint for 'recover' and 'scan' in nA
            "change_gain_height": 1.8,          # Lift while the gain is changed in nm
            "change_gain_current": 0.1,         # Current setpoint for 'operate' in nA
            "wait_time": 1.0,                   # Wait after changing the gain in s
        },
}
 
tip_params={
        # perform_single_pulse
        "pulse": {
            "pulse_height": None,               # Tip height of the pulse in nm, None: use Tip_height
            "pulse_bias": 1.5,                  # Bias of the pulse in V
            "pulse_width": 0.2,                 # Length of the pulse in s
        },
 
        # tip_form_action_shaper
        "shaper": {
            "tip_height": None,                 # Indentation in nm (negative: towards the surface), None: random within tip_form_z_range
            "tip_bias": 0,                      # Bias after the first ramp in V
            "tip_form_z_range": [-0.9, -1.2],   # Range of the random indentation in nm
            "tip_form_len_nm": 30,              # Random position within this size in nm
            "tip_form_region_candidates": [[-32, 132], [-32, 19], [-32, -80], [-32, -215], [-32, -300]],   # Regions in nm, the closest is used
            "selection_mode": "random",         # "random" or "closest"
        },
 
        # tip_form_action_IZ
        "IZ": {
            "move_height_num": 100,             # Number of height steps for the indentation
            "test_bias": 0.05,                  # Bias during the I-Z curve in V
            "retract_height_num": 20,           # Maximum number of height steps to find zero current
            "interval": 0.005,                  # Height step in nm
            "tip_form_len_nm": 10,              # Random position within this size in nm
            "scan_bias": 0.1,                   # Bias after the I-Z curve in V
            "wait_time": 0.2,                   # Wait after each height step in s
            "save_name": None,                  # File name to save the I-Z curves, None: not saved
            "change_gain": True,                # Change the current gain during the I-Z curve
            "tip_form_region_candidates": [[-100, -100], [100, -100], [100, 100], [-100, 100]],   # Regions in nm, the closest is used
        },
}
 
 
move_params={
        # perform_single_move
        "single_move": {
            "drop_mol": True,                   # Drop the molecule at the end
            "plot_signal": False,               # Plot the signal of each move
        },
 
        # drop_mol
        "drop": {
            "mode": "loose",                    # 'loose' (lower the current to Move_drop_current) or 'tight' (lift the tip)
            "drop_height": 0.8,                 # Lift for 'tight' in nm
        },
 
        # perform_move_params_height_search
        "height_search": {
            "move_bias_start": 0.001,           # First bias in V
            "move_bias_step": 0.01,             # Bias step in V
            "move_bias_num": 1,                 # Number of bias values
            "move_height_start": 0.0,           # First height towards the surface in nm
            "move_height_step": 0.001,          # Height step in nm
            "move_height_num": 10,              # Number of heights
            "plot_signal": False,               # Plot the current of each move
            "plot_show": True,                  # Show the plot at the end
            "back_to_ref_height": True,         # Go back to the start at the reference height before each move
            "back_to_ref_diff_y_thres": 3,      # Detour in y on the way back in nm
            "main_nanonis_directory": None,     # Folder Nanonis writes to, must be given
            "save_name": "Height",              # Name of the saved files
            "save_folder": None,                # Copy the files to this folder, None: no copy
            "warn": True,                       # Stop at zero bias or a height above 1 nm
        },
 
        # perform_move_params_current_search
        "current_search": {
            "move_bias_start": 0.001,           # First bias in V
            "move_bias_step": 0.01,             # Bias step in V
            "move_bias_num": 1,                 # Number of bias values
            "move_current_start": 0.01,         # First current in nA
            "move_current_step": 0.1,           # Current step in nA
            "move_current_num": 100,            # Number of currents
            "plot_signal": False,               # Plot the height of each move
            "plot_show": True,                  # Show the plot at the end
            "back_to_ref_current": True,        # Go back to the start at Move_scan_current before each move
            "back_to_ref_diff_y_thres": 3,      # Detour in y on the way back in nm
            "main_nanonis_directory": None,     # Folder Nanonis writes to, must be given
            "save_name": "Current",             # Name of the saved files
            "save_folder": None,                # Copy the files to this folder, None: no copy
            "warn": True,                       # Stop at zero bias
        },
 
        # generate_move_path
        "path": {
            "method": "direct",                 # 'direct', 'rrt', 'rrt_star', 'astar_fast' or 'custom'
            "custom_path": None,                # Path for 'custom', list of [x, y] in nm
            "step_size": 2.0,                   # Longest step in nm
            "max_iter": 3000,                   # Maximum number of iterations
            "grid_size": 0.2,                   # Resolution for 'astar_fast' in nm
            "bound_margin": 3,                  # Margin around start and goal in nm
            "goal_threshold": 0.5,              # Distance to the goal to stop in nm
            "goal_bias": 0.1,                   # Probability to try the goal directly
            "rewiring_radius": 1.0,             # Radius for 'rrt_star' in nm
            "verbose": False,                   # Print details for 'rrt_star'
        },
 
        # change_calibration
        "calibration": {
            "channel": None,                    # Gain index, None: 11 for 'operate', 13 for 'scan'
            "mode": "operate",                  # 'operate' or 'scan'
            "calib_bias": 0.0,                  # Bias while the gain is changed in V
            "change_gain_height": 1.8,          # Lift while the gain is changed in nm
            "change_gain_current": 0.1,         # Current setpoint for 'operate' in nA
        },
}
 
 
# image analysis (img_modules)
img_params={
        # img_global_property.analyze
        "analyze": {
            "min_area": 10,                     # Smallest spot in pixels
            "max_area": 1000,                   # Largest spot in pixels
            "streak_rows": 5,                   # Height of the filter to find streaks in rows, larger for wide noisy bands
            "min_terrace_area": 500,            # Smallest terrace in pixels
        },

        # img_all_evaluator.score_img
        "score": {
            "streak_amplitude": 0.011,          # Tip is 'bad' above this value
            "large_scan_size": 50,              # Scans from this width on use max_terraces_large in nm
            "max_terraces_small": 3,            # Region is 'bad' with more terraces, small scan
            "max_terraces_large": 6,            # Region is 'bad' with more terraces, large scan
            "min_height_range": 0.2,            # Region is 'bad' (nothing on it) below this height range in nm
        },

        # img_all_evaluator.evaluate_img_mol_prop
        "molecules": {
            "mol_area_limit": [2, 6],           # Area of a molecule (min, max) in nm2
            "mode": "large",                    # 'small' or 'large' image
            "gradient": True,                   # Detect on the gradient of the image ('large' only)
        },

        # img_all_evaluator.evaluate_mol_terraces
        "mol_terraces": {
            "ring_radius_px": 8,                # Ring around the molecule to find its terrace in pixels
            "gap_px": 2,                        # Inner radius of the ring in pixels
            "au_max_height": 0.05,              # 'au' below this height above the lowest terrace in nm
            "nacl_height": [0.13, 0.50],        # 'one_nacl' within this height (min, max) in nm, else 'other'
        },

        # img_all_evaluator.determine_points_au_nacl
        "points_au": {
            "point_num": 10,                    # Maximum number of points
            "point_dist_thres": 10,             # Smallest distance between points in pixels
            "min_terrace_dist_nm": 10,          # Smallest distance to the terrace edge in nm
        },
        "points_nacl": {
            "point_num": 10,                    # Maximum number of points per terrace
            "point_dist_thres": 20,             # Smallest distance between points in pixels
            "min_terrace_dist_nm": 0,           # Smallest distance to the terrace edge in nm
        },
}


scan_params={
        # set_new_ref_point_height
        "ref_point": {
            "adjust_ref_height": None,          # Move towards the surface from the reference height in nm, None: no move
            "safe_height": 5,                   # Lift before moving to the reference point in nm
        },
 
        # detect_img_global_properties
        "global_properties": {
            "channel": 30,                      # Channel of the image
            "direction": 1,                     # 1: forward, 0: backward
            "plot_img": True,                   # Show the image
            **img_params["analyze"],            # min_area, max_area, streak_rows, min_terrace_area
        },
 
        # detect_molecules_from_contours
        "contours": {
            "channel": 30,                      # Channel of the image
            "direction": 1,                     # 1: forward, 0: backward
            "mode": "small",                    # 'small' or 'large' image
            "mol_area_limit": [1.0, 3.5],       # Area of a molecule (min, max) in nm2
            "mol_circularity_limit": [0.001, 1.6],  # Circularity of a molecule (min, max)
            "from_points": True,                # Return all detected points as well
            "gradient": True,                   # Detect on the gradient of the image ('large' only)
            "plot_img": True,                   # Show the image
        },
 
        # detect_molecules_from_blobs
        "blobs": {
            "channel": 30,                      # Channel of the image
            "direction": 1,                     # 1: forward, 0: backward
            "mol_area_limit": [1.0, 3.5],       # Area of a molecule (min, max) in nm2
            "filter_by_color": False,           # Filter the blobs by brightness
            "plot_img": True,                   # Show the image
        },
}
 
 
diss_params={
        # set_diss_biasspectr, the lists have one value per segment
        "biasspectr": {
            "diss_start": 1.0,                  # First bias in V
            "diss_end": 1.0,                    # Last bias in V
            "initial_settling_time": [1.0, 1.0, 1.0, 1.0, 1.0],             # in s
            "settling_time": [50e-6, 50e-6, 50e-6, 50e-6, 50e-6],           # in s
            "integration_time": [50e-6, 200e-6, 200e-6, 200e-6, 50e-6],     # in s
            "steps": [64, 20, 30, 20, 64],      # Number of points
            "lockin_run": [0, 0, 0, 0, 0],      # 1: lock-in on
        },
}
 
 
assem_params={
        # perform_move_action
        "move": {
            "move_bias": 0.01,                  # Bias during the move in V
            "move_current": 2.5,                # Current setpoint during the move in nA
            "move_speed": 4,                    # Move speed in nm/s
            "drop_current": 0.001,              # Current setpoint to drop the molecule in nA
            "scan_current": 0.005,              # Current setpoint before and after the move in nA
            "scan_bias": 1.0,                   # Bias after the move in V
        },
}
 
 