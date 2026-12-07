import numpy as np
from scipy.spatial.distance import cdist
import sys
# sys.path.append("c:\\Users\\wun2\\github\\AutoOSS_20251126")
sys.path.append("C:\\Users\\LT-AFM9\\Nian_folder\\github\\AutoOSS_nanonis_20260114\\AutoOSS_nanonis")

from AutoOSS.nanonisTCP.nanonisController import nanonisController




def tip_form_action(nano_control: nanonisController, tip_form_z_range: list = [-0.9, -1.2], tip_form_len_nm: float = 30, tip_form_region_candidates: list = [[-32, 132], [-32, 19], [-32, -80], [-32, -215], [-32, -300]]):
    ''' unit: nm'''  
    
    print('start tip forming now')

    # tip_form_region_candidates=np.array([[-170, 180.0], [150, 180.0], [-150, -180.0], [150.0, -180]])

    tip_form_region_candidates=np.array(tip_form_region_candidates)
    scan_mid_x, scan_mid_y, scan_len_x, scan_len_y, scan_angle = nano_control.Scan.FrameGet()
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

    tip_form_x, tip_form_y=float(f'{tip_form_x}e-9'), float(f'{tip_form_y}e-9')

    upper_limit=tip_form_z_range[1]
    lower_limit=tip_form_z_range[0]
    tip_form_z=lower_limit+np.random.rand()*(upper_limit-lower_limit)              
    tip_form_z=float(f'{tip_form_z}e-9')


    
    nano_control.FolMe.XYPosSet(tip_form_x, tip_form_y, Wait_end_of_move=True)
    nano_control.TipShaper.PropsSet(Tip_lift=tip_form_z, Bias_lift=1, Restore_feedback=1)

    Switch_off_delay,Change_bias,Bias,Tip_lift,Lift_time_1,Bias_lift,Bias_settling_time,Lift_height,Lift_time_2,End_wait_time,Restore_feedback = nano_control.TipShaper.PropsGet()


    # print("Tip Lift: %f m" % Tip_lift)
    # print("Lift_time_1: %f s" % Lift_time_1)
    # print("Bias_lift: %f V" % Bias_lift)
    # print("Bias settling time: %f s" % Bias_settling_time)
    # print("Lift_height: %f m" % Lift_height)

    nano_control.TipShaper.Start(wait_until_finished=1,timeout=30)



def check_tip_state(scan_action, scan_params_check_tip, check_tip_region=[[-50, -150], [-30, -120]]):
    """
    Check the tip state and return True if the tip is in good condition, otherwise False.
    scan_action: ScanAction object to perform scans.
    scan_params_check_tip: dict containing scan parameters for tip checking.
    
    Returns:
    bool: True if tip is good, False otherwise.
    """
    # Placeholder for actual tip state checking logic
    tip_good = False  # Replace with actual check
    
    
    select_tip_idx=np.random.randint(0, len(check_tip_region))
    tip_check_center=check_tip_region[select_tip_idx]
    
    scan_params_check_tip["Scan_center_x"] = tip_check_center[0]
    scan_params_check_tip["Scan_center_y"] = tip_check_center[1]
    
    scan_action.update_params(params_dict=scan_params_check_tip)
    scan_action.perform_single_scan()
    mol_candidates, mol_obs, mol_candidates_obs = scan_action.detect_molecules(channel=30, mol_area_limit=[0.5, 5], pixels=256)
    if len(mol_candidates)>0 and len(mol_candidates)<=3:
        tip_good=True
        print('Tip is in good condition.')
    else:
        tip_good=False
        print('Tip is bad, needs to be changed or conditioned.')
    
    return tip_good    