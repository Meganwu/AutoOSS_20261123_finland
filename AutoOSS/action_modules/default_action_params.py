

x_nm, y_nm, w_nm, h_nm, angle = 0, 0, 50, 50, 0
print(x_nm, y_nm, w_nm, h_nm, angle)

scan_params_large={"Scan_speed": 150,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y":  0,                   # Center y position in nm  
        "Scan_size_w": w_nm,                       # Scan image size in nm
        "Scan_size_h": h_nm,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 0.2,                      # Sample bias in V
        "Scan_current": 0.01,                    # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        # "Scan_proportional_gain": 0.0012,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0001,        # Scan time constant in s
        "Scan_save_name": "before_"
}


scan_params_middle={"Scan_speed": 120,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y": 0,                   # Center y position in nm  
        "Scan_size_w": 25,                       # Scan image size in nm
        "Scan_size_h": 25,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 0.2,                      # Sample bias in V
        "Scan_current": 0.01,                   # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        # "Scan_proportional_gain": 0.0012,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0001,        # Scan time constant in s
        "Scan_save_name": "before_"
}




scan_params_small={"Scan_speed": 60,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y": 0,                   # Center y position in nm  
        "Scan_size_w": 7,                       # Scan image size in nm
        "Scan_size_h": 7,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 0.2,                      # Sample bias in V
        "Scan_current": 0.01,                   # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        # "Scan_proportional_gain": 0.0012,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0003,        # Scan time constant in s
        "Scan_save_name": "before_"
}



diss_params_intact={
        # "Diss_tip_x": None,                      # (X_center) in nm
        # "Diss_tip_y": None,                      # (Y_center) in nm
        # "Diss_ref_point_x": None,                       # Reference point position x in nm during the dissociation
        # "Diss_ref_point_y": None,                       # Reference point position y in nm during the dissociation
        "Diss_ref_dist_x": 0,                       # Tip position x refered to fix point in nm during the dissociation
        "Diss_ref_dist_y": 0,                       # Tip position y refered to fix point in nm during the dissociation
        "Diss_ref_dist_angle": 0,                        # Tip position angle refered to fix point in degrees during the dissociation
        "Diss_bias": 2.5,                      # Sample bias in V
        "Diss_current": 0.01,                    # Tunneling current setpoint in nA
        "Diss_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Diss_mode": "Constant Height",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Diss_from_ref": False,                      # Design dissociation tip positions from reference point
        "Diss_sweep_mode": 'MLS',                     # 'Linear' or 'MLS'(Multi Segment)
        "Diss_save_name": "before_",  # Series name for saving scans
}

move_params_intact={
        "Move_speed": 1.0,                      # Move speed in nm/s
        "Move_scan_speed": 100,                 # Scan speed in nm/s
        "Move_bias": 0.02,                      # Sample bias in V
        "Move_current": 3,                    # Tunneling current setpoint in nA
        "Move_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Move_scan_current": 0.01,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_scan_bias": 0.2,                # back to Scan bias in A (used in Constant Current mode)
        "Move_drop_current": 0.001,              # current to drop a molecule to after move in nA (used in Constant Current mode)
        "Move_mode": "Constant Height",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Move_from_ref": False,                      # Design move positions from reference point
        "Move_save_name": "SPM_Move_",  # Series name for saving scans
}

diss_params_intact={
        # "Diss_tip_x": None,                      # (X_center) in nm
        # "Diss_tip_y": None,                      # (Y_center) in nm
        # "Diss_ref_point_x": None,                       # Reference point position x in nm during the dissociation
        # "Diss_ref_point_y": None,                       # Reference point position y in nm during the dissociation
        "Diss_ref_dist_x": 0,                       # Tip position x refered to fix point in nm during the dissociation
        "Diss_ref_dist_y": 0,                       # Tip position y refered to fix point in nm during the dissociation
        "Diss_ref_dist_angle": 0,                        # Tip position angle refered to fix point in degrees during the dissociation
        "Diss_bias": 2.5,                      # Sample bias in V
        "Diss_current": 0.01,                    # Tunneling current setpoint in nA
        "Diss_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Diss_mode": "Constant Height",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Diss_from_ref": False,                      # Design dissociation tip positions from reference point
        "Diss_sweep_mode": 'MLS',                     # 'Linear' or 'MLS'(Multi Segment)
        "Diss_save_name": "before_",  # Series name for saving scans
}

move_params_intact={
        "Move_speed": 1.0,                      # Move speed in nm/s
        "Move_scan_speed": 100,                 # Scan speed in nm/s
        "Move_bias": 0.02,                      # Sample bias in V
        "Move_current": 3,                    # Tunneling current setpoint in nA
        "Move_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Move_scan_current": 0.01,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_scan_bias": 0.2,                # back to Scan bias in A (used in Constant Current mode)
        "Move_drop_current": 0.001,              # current to drop a molecule to after move in nA (used in Constant Current mode)
        "Move_mode": "Constant Height",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Move_from_ref": False,                      # Design move positions from reference point
        "Move_change_calibration": True,
        "Move_save_name": "SPM_Move_",  # Series name for saving scans
}

move_params_radical1={
        "Move_speed": 4.0,                      # Move speed in nm/s
        "Move_scan_speed": 100,                 # Scan speed in nm/s
        "Move_bias": 0.003,                      # Sample bias in V
        "Move_current": 4,                    # Tunneling current setpoint in nA
        "Move_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Move_scan_current": 0.01,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_scan_bias": 0.2,                # back to Scan bias in A (used in Constant Current mode)
        "Move_drop_current": 0.001,              # current to drop a molecule to after move in nA (used in Constant Current mode)
        "Move_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Move_from_ref": False,                      # Design move positions from reference point
        "Move_change_calibration": True,
        "Move_save_name": "SPM_Move_",  # Series name for saving scans
}

move_params_radical2={
        "Move_speed": 1.0,                      # Move speed in nm/s
        "Move_scan_speed": 100,                 # Scan speed in nm/s
        "Move_bias": 0.001,                      # Sample bias in V
        "Move_current": 5,                    # Tunneling current setpoint in nA
        "Move_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Move_scan_current": 0.01,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_scan_bias": 0.2,                # back to Scan bias in A (used in Constant Current mode)
        "Move_drop_current": 0.001,              # current to drop a molecule to after move in nA (used in Constant Current mode)
        "Move_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Move_from_ref": False,                      # Design move positions from reference point
        "Move_change_calibration": True,
        "Move_save_name": "SPM_Move_",  # Series name for saving scans
}


move_params_dimer={
        "Move_speed": 4.0,                      # Move speed in nm/s
        "Move_scan_speed": 100,                 # Scan speed in nm/s
        "Move_bias": 0.001,                      # Sample bias in V
        "Move_current": 6,                    # Tunneling current setpoint in nA
        "Move_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Move_scan_current": 0.01,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_scan_bias": 0.2,                # back to Scan bias in A (used in Constant Current mode)
        "Move_drop_current": 0.001,              # current to drop a molecule to after move in nA (used in Constant Current mode)
        "Move_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Move_from_ref": False,                      # Design move positions from reference point
        "Move_change_calibration": True,
        "Move_save_name": "SPM_Move_",  # Series name for saving scans
}


move_params_br={
        "Move_speed": 4.0,                      # Move speed in nm/s
        "Move_scan_speed": 100,                 # Scan speed in nm/s
        "Move_bias": 0.001,                      # Sample bias in V
        "Move_current": 3,                    # Tunneling current setpoint in nA
        "Move_height": 0.01,                    # Scan height in nm (used in Constant Height mode)
        "Move_scan_current": 0.01,              # back to Scan tunneling current setpoint in nA (used in Constant Current mode)
        "Move_scan_bias": 0.2,                # back to Scan bias in A (used in Constant Current mode)
        "Move_drop_current": 0.001,              # current to drop a molecule to after move in nA (used in Constant Current mode)
        "Move_mode": "Constant Current",       # Scan mode: 'Constant Current' or 'Constant Height'
        "Move_from_ref": False,                      # Design move positions from reference point
        "Move_change_calibration": True,
        "Move_save_name": "SPM_Move_",  # Series name for saving scans
}



scan_params_check_tip={"Scan_speed": 35,                      # Scan speed in nm/s
                   "Scan_center_x": 0,                   # Center x position in nm
                   "Scan_center_y": 0,                   # Center y position in nm  
        "Scan_size_w": 8,                       # Scan image size in nm
        "Scan_size_h": 8,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias": 0.2,                      # Sample bias in V
        "Scan_current": 0.01,                   # Tunneling current in nA
        # "Scan_proportional_gain": 0.0012,        # Scan P gain proportional nm
        "Scan_time_constant": 0.0003,        # Scan time constant in s
        "Scan_save_name": "before_"
}

