
# Large scan regions





# Scan parameters for different scan sizes


scan_params_small={"Scan_speed": 25,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y": 0,                   # Center y position in nm  
        "Scan_size_w": 5,                       # Scan image size in nm
        "Scan_size_h": 5,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 1.0,                      # Sample bias in V
        "Scan_current": 0.005,                   # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        "Scan_proportional_gain": 0.005,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0001,        # Scan time constant in s
        "Scan_save_name": "before_"
}


scan_params_default={"Scan_speed": 600,                      # Scan speed in nm/s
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



scan_params_large={"Scan_speed": 800000,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y":  0,                   # Center y position in nm  
        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_size_h": 20,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 1.2,                      # Sample bias in V
        "Scan_current": 0.002,                    # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        "Scan_proportional_gain": 0.005,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0001,        # Scan time constant in s
        "Scan_save_name": "before_"
        
}





# Dissociation parameters 


diss_params_intact={
        # "Diss_tip_x": None,                      # (X_center) in nm
        # "Diss_tip_y": None,                      # (Y_center) in nm
        # "Diss_ref_point_x": None,                       # Reference point position x in nm during the dissociation
        # "Diss_ref_point_y": None,                       # Reference point position y in nm during the dissociation
        "Diss_ref_dist_x": 0,                       # Tip position x refered to fix point in nm during the dissociation
        "Diss_ref_dist_y": 0,                       # Tip position y refered to fix point in nm during the dissociation
        "Diss_ref_dist_angle": 0,                        # Tip position angle refered to fix point in degrees during the dissociation
        "Diss_bias": 2.5,                      # Sample bias in V
        "Diss_current": 0.1,                    # Tunneling current setpoint in nA
        "Diss_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Diss_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Diss_from_ref": False,                      # Design dissociation tip positions from reference point
        "Diss_sweep_mode": 'MLS',                     # 'Linear' or 'MLS'(Multi Segment)
        "Diss_save_name": "before_",  # Series name for saving scans
}


# Movement parameters 

move_params_intact={
        "Move_speed": 1,                      # Move speed in nm/s
        "Move_scan_speed": 100,                 # Scan speed in nm/s
        "Move_bias": -0.05,                      # Sample bias in V
        "Move_current": 0.06,                    # Tunneling current setpoint in nA
        "Move_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Move_scan_current": 0.005,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_scan_bias": 1.0,                # back to Scan bias in A (used in Constant Current mode)
        "Move_drop_current": 0.002,              # current to drop a molecule to after move in nA (used in Constant Current mode)
        "Move_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Move_from_ref": True,                      # Design move positions from reference point
        "Move_save_name": "SPM_Move_",  # Series name for saving scans
        "Move_change_calibration": False,          # Whether to change calibration to current scan before move
}




