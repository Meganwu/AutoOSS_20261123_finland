

import time
import numpy as np
import matplotlib.pyplot as plt
import pickle
from scipy.spatial.distance import cdist as cdist



import cv2
import numpy as np
from matplotlib import pyplot as plt

def test_diff_bias(scan_action,nano_control, scan_bias=0.1, scan_current=0.015, save_name=None):
    bias_lists=[0.1, 0.05, 0.02, 0.015, 0.01, 0.005, 0.002, 0.001, -0.001, -0.002, -0.005, -0.01, -0.015, -0.02, -0.05, -0.1]

    for bias in bias_lists:

        scan_action.Scan_bias=bias
        scan_action.Scan_current=scan_current
        scan_action.perform_single_scan()
        scan_action.save_scan_info(save_name=f"{save_name}_{bias}_{scan_current}.pkl")
        if bias==0.001:
            nano_control.ZController.OnOffSet(False)
            start_z=nano_control.ZController.ZPosGet()          # obtain current z position, in meter
            z_value=start_z+1*1e-9
            time.sleep(0.5)
            nano_control.ZController.ZPosSet(z_value)
            time.sleep(0.5)
            nano_control.Bias.Set(-0.001)
            time.sleep(1)
            nano_control.ZController.OnOffSet(True)
        elif bias==-0.1:
            nano_control.ZController.OnOffSet(False)
            start_z=nano_control.ZController.ZPosGet()          # obtain current z position, in meter
            z_value=start_z+1*1e-9
            time.sleep(0.5)
            nano_control.ZController.ZPosSet(z_value)
            time.sleep(0.5)
            nano_control.Bias.Set(0.1)
            scan_action.Scan_bias=scan_bias
            scan_action.Scan_current=scan_current
            time.sleep(1)
            nano_control.ZController.OnOffSet(True)

def test_dI2_dV2(nano_control, ref_point=[134, -364], amplitude=0.0005, amplitude_default=0.01, dI2_dV2_bias=0.04, scan_bias=0.1, dI2_dV2_height_num=20, interval=0.01, wait_time=0.2, save_name=None, change_gain=False):
    # amplitude: modulation amplitude in Volt
    tip_pos_x, tip_pos_y=float(ref_point[0]), float(ref_point[1])

    nano_control.ZController.OnOffSet(True)
    nano_control.LockIn.ModOnOffSet(modulator_number=1,lockin_onoff=1)
    nano_control.LockIn.ModAmpSet(1, amplitude)
    time.sleep(2)
    nano_control.FolMe.XYPosSet(tip_pos_x*1e-9, tip_pos_y*1e-9, Wait_end_of_move=True)
    # nano_control.LockIn.ModOnOffSet(modulator_number=1,lockin_onoff=1)
    time.sleep(1)
                                
    nano_control.Bias.Set(dI2_dV2_bias) 

    time.sleep(1)
    nano_control.ZController.OnOffSet(False)

    start_z=nano_control.ZController.ZPosGet()          # obtain current z position, in meter

   

    if change_gain:
        change_calibration(nano_control, mode='operate')

    


    
    # nano_control.ZController.OnOffSet(False)

    for height_id in range(dI2_dV2_height_num):


        z_value=start_z-height_id*interval*1e-9
        nano_control.ZController.ZPosSet(z_value)
        time.sleep(wait_time)


    nano_control.BiasSpectr.MLSModeSet(sweep_mode="linear")
    nano_control.BiasSpectr.LimitsSet(start_value=dI2_dV2_bias,end_value=-dI2_dV2_bias)


    vert_data=nano_control.BiasSpectr.Start(get_data=1,save_base_name="dI2_dV2")

    with open(f"{save_name}_dI2_dV2.pkl", 'wb') as f:
        pickle.dump(vert_data, f)


    plt.plot(vert_data['data_dict']['Bias (V)'], vert_data['data_dict']['LI Demod 2 Y (A)'], label='forward')
    plt.plot(vert_data['data_dict']['Bias [bwd] (V)'], vert_data['data_dict']['LI Demod 2 Y [bwd] (A)'], label='backward')
    plt.legend()

    plt.xlabel('Bias (V)')
    plt.ylabel('dI2/dV2 (A)')

    if change_gain:
        change_calibration(nano_control, mode='recover')


    nano_control.ZController.OnOffSet(True)
    nano_control.Bias.Set(scan_bias) 
    nano_control.LockIn.ModAmpSet(1, amplitude_default)
    nano_control.LockIn.ModOnOffSet(modulator_number=1,lockin_onoff=0)



def test_dI_dV(nano_control, ref_point=[134, -364], dI_dV_bias=1.0, scan_bias=0.1, dI_dV_height_num=10, interval=0.01, wait_time=0.2, save_name=None, change_gain=False):
    tip_pos_x, tip_pos_y=float(ref_point[0]), float(ref_point[1])

    nano_control.ZController.OnOffSet(True)
    nano_control.LockIn.ModOnOffSet(modulator_number=1,lockin_onoff=1)
    time.sleep(2)
    nano_control.FolMe.XYPosSet(tip_pos_x*1e-9, tip_pos_y*1e-9, Wait_end_of_move=True)
    # nano_control.LockIn.ModOnOffSet(modulator_number=1,lockin_onoff=1)
    time.sleep(1)
                                
    nano_control.Bias.Set(dI_dV_bias) 

    time.sleep(1)
    nano_control.ZController.OnOffSet(False)

    if change_gain:
        change_calibration(nano_control, mode='operate')


    start_z=nano_control.ZController.ZPosGet()          # obtain current z position, in meter
    # nano_control.ZController.OnOffSet(False)

    for height_id in range(dI_dV_height_num):


        z_value=start_z-height_id*interval*1e-9
        nano_control.ZController.ZPosSet(z_value)
        time.sleep(wait_time)


    nano_control.BiasSpectr.MLSModeSet(sweep_mode="linear")
    nano_control.BiasSpectr.LimitsSet(start_value=dI_dV_bias,end_value=-dI_dV_bias)


    vert_data=nano_control.BiasSpectr.Start(get_data=1,save_base_name="dI_dV")

    with open(f"{save_name}_dI_dV.pkl", 'wb') as f:
        pickle.dump(vert_data, f)


    plt.plot(vert_data['data_dict']['Bias (V)'], vert_data['data_dict']['LI Demod 1 Y (A)'], label='forward')
    try:
        plt.plot(vert_data['data_dict']['Bias [bwd] (V)'], vert_data['data_dict']['LI Demod 1 Y [bwd] (A)'], label='backward')
    except KeyError:
        print("Backward data not available.")
    plt.legend()

    plt.xlabel('Bias (V)')
    plt.ylabel('dI/dV (A)')

    if change_gain:
        change_calibration(nano_control, mode='recover')


    nano_control.ZController.OnOffSet(True)
    nano_control.Bias.Set(scan_bias) 
    nano_control.LockIn.ModOnOffSet(modulator_number=1,lockin_onoff=0)
    


def test_I_Z(nano_control, ref_point=[134, -364], move_height_num=55, test_bias=0.005, scan_bias=0.1, interval=0.005, retract_height_num=60, wait_time=0.2, save_name='IZ_test', change_gain=False):

    nano_control.ZController.OnOffSet(True)
                
    Move_ref_point_x, Move_ref_point_y=ref_point[0], ref_point[1]

    nano_control.FolMe.XYPosSet(Move_ref_point_x*1e-9, Move_ref_point_y*1e-9, Wait_end_of_move=True)  # Select the refer point as the highest reference
        
    nano_control.Bias.Set(test_bias) 
    nano_control.ZController.OnOffSet(False)
    time.sleep(1)

    
    if change_gain:
        change_calibration(nano_control, mode='operate')



    data_IZ_indent=[]
    data_IZ_retract=[]
                
    # indent to here to test the move height and current change during move
    start_z=nano_control.ZController.ZPosGet()


    # determine the retract_height_ref : near 10 pA

    for height_id in range(retract_height_num):  
    
        z_value=start_z+(height_id*interval*1e-9)
        nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point

        time.sleep(wait_time)

        current_z=nano_control.Current.Get()

        if current_z<1e-12:
            retract_height_ref=height_id*interval
            break
    if current_z>=1e-12:
        retract_height_ref=0.2
    print(f"Retract height reference: {retract_height_ref} nm")
        
    for height_id in range(move_height_num):  
    
        z_value=start_z+(retract_height_ref*1e-9)-(height_id*interval*1e-9)
        nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point

        time.sleep(wait_time)

        current_z=nano_control.Current.Get()
        data_IZ_indent.append([z_value, height_id*interval, current_z])
        # print(f"Height: {z_value*1e9:.2f} nm, Current: {current_z*1e9:.2f} nA")


    # retract tip back to the original height

    for height_id in range(move_height_num):  

        z_value=start_z+(retract_height_ref*1e-9)-((move_height_num-1-height_id)*interval*1e-9)
        nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point

        time.sleep(wait_time)

        current_z=nano_control.Current.Get()
        data_IZ_retract.append([z_value, (move_height_num-1-height_id)*interval, current_z])
        # print(f"Height: {z_value*1e9:.2f} nm, Current: {current_z*1e9:.2f} nA")


    # Back to scanning mode to test 

    
    if change_gain:
        change_calibration(nano_control, mode='recover')

    nano_control.ZController.OnOffSet(True)

    nano_control.Bias.Set(scan_bias) 

    data_IZ_indent=np.array(data_IZ_indent)
    data_IZ_retract=np.array(data_IZ_retract)

    plt.plot(data_IZ_indent[:, 0]-start_z, np.log10(data_IZ_indent[:, 2]), label='Indentation')
    plt.plot(data_IZ_retract[:, 0]-start_z, np.log10(data_IZ_retract[:, 2]), label='Retraction')
    plt.xlabel('Height (nm)')       
    plt.ylabel('log10(Current) (A)')
 
    plt.vlines(start_z-start_z, ymin=np.log10(data_IZ_indent[:, 2]).min(), ymax=np.log10(data_IZ_indent[:, 2]).max().item(), color='gray', linestyle='--', label='Start Z')
    plt.scatter(data_IZ_indent[0, 0]-start_z, np.log10(data_IZ_indent[0, 2]), color='blue', label='Start Point')
    plt.scatter(data_IZ_retract[-1, 0]-start_z, np.log10(data_IZ_retract[-1, 2]), color='orange', label='End Point')
    plt.legend()
    np.savez(f"{save_name}_IZ.npz", data_IZ_indent=data_IZ_indent, data_IZ_retract=data_IZ_retract, start_z=start_z)
    return data_IZ_indent, data_IZ_retract


def tip_form_indent(nano_control, move_height_num=100, test_bias=0.05, retract_height_num=20, interval=0.005, tip_form_len_nm = 10, scan_bias=0.1, wait_time=0.2, save_name=None, change_gain=True, tip_form_region_candidates = [[-100, -100], [100, -100], [100, 100], [-100, 100]]):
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

    # upper_limit=tip_form_z_range[1]
    # lower_limit=tip_form_z_range[0]
    # tip_form_z=lower_limit+np.random.rand()*(upper_limit-lower_limit)              
    # tip_form_z=float(f'{tip_form_z}e-9')



    nano_control.FolMe.XYPosSet(tip_form_x, tip_form_y, Wait_end_of_move=True)
    nano_control.Bias.Set(test_bias)

    nano_control.ZController.OnOffSet(False)

    
    if change_gain:
        change_calibration(nano_control, mode='operate')

    # start_z=nano_control.ZController.ZPosGet()
    
    # z_value=start_z-tip_form_z
    # nano_control.ZController.ZPosSet(z_value) 


    data_IZ_indent=[]
    data_IZ_retract=[]
                
    # indent to here to test the move height and current change during move
    start_z=nano_control.ZController.ZPosGet()

    for height_id in range(retract_height_num):  
    
        z_value=start_z+(height_id*interval*1e-9)
        nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point

        time.sleep(wait_time)

        current_z=nano_control.Current.Get()

        if current_z<1e-12:
            retract_height_ref=height_id*interval
            break
    if current_z>=1e-12:
        retract_height_ref=0.2

    print(f"Retract height reference: {retract_height_ref} nm")

    for height_id in range(move_height_num):  
    
        z_value=start_z+(retract_height_ref*1e-9)-(height_id*interval*1e-9)
        nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point

        time.sleep(wait_time)

        current_z=nano_control.Current.Get()
        data_IZ_indent.append([z_value, height_id*interval, current_z])
        # print(f"Height: {z_value*1e9:.2f} nm, Current: {current_z*1e9:.2f} nA")


    # retract tip back to the original height

    for height_id in range(move_height_num):  

        z_value=start_z+(retract_height_ref*1e-9)-((move_height_num-1-height_id)*interval*1e-9)
        nano_control.ZController.ZPosSet(z_value)   # update height according to the reference point

        time.sleep(wait_time)

        current_z=nano_control.Current.Get()
        data_IZ_retract.append([z_value, (move_height_num-1-height_id)*interval, current_z])
        # print(f"Height: {z_value*1e9:.2f} nm, Current: {current_z*1e9:.2f} nA")


    # Back to scanning mode to test 

    
    if change_gain:
        change_calibration(nano_control, mode='recover')

    nano_control.ZController.OnOffSet(True)

    nano_control.Bias.Set(scan_bias) 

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

    nano_control.ZController.OnOffSet(True)
    return data_IZ_indent, data_IZ_retract


def change_calibration(nano_control, channel=None, mode='move', offset_7=0.0396, calib_bias=0.0, scan_bias=0.1, scan_current=0.015, change_gain_height=1.8, change_gain_current=0.1):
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
    bias_now=nano_control.Bias.Get()
  
    

    nano_control.ZController.OnOffSet(False)
    time.sleep(1)

    
    start_z=nano_control.ZController.ZPosGet() 

    print(f"Current bias: {bias_now} V, height: {start_z*1e9} nm before changing calibration")


    z_value=start_z+change_gain_height*1e-9
    nano_control.ZController.ZPosSet(z_value)
    time.sleep(1)


    if mode=='operate':
        if channel is None:
            channel=11
        nano_control.Bias.Set(calib_bias)
        time.sleep(1)
        nano_control.Current.GainSet(channel)
        nano_control.ZController.SetpntSet(change_gain_current*1e-9)
        nano_control.Bias.Set(bias_now)
        nano_control.ZController.ZPosSet(start_z)           # Back to original height
        calib_factor, calib_offset=nano_control.Current.CalibrGet()
        nano_control.Current.CalibrSet(calib_factor, offset_7*1e-9)
        time.sleep(1)  

        print(f"Current bias: {bias_now} V, height: {nano_control.ZController.ZPosGet() *1e9} nm before changing calibration")
    
    elif mode=='recover':
        if channel is None:
            channel=13
        nano_control.Bias.Set(calib_bias)
        time.sleep(1)
        nano_control.Current.GainSet(channel)
        nano_control.ZController.SetpntSet(scan_current*1e-9)
        nano_control.Bias.Set(bias_now)
        nano_control.ZController.ZPosSet(start_z)           # Back to original height
        time.sleep(1)         
        
        print(f"Current bias: {bias_now} V, height: {nano_control.ZController.ZPosGet() *1e9} nm before changing calibration")

    elif mode=='scan':
        if channel is None:
            channel=13
        nano_control.Bias.Set(calib_bias)
        time.sleep(1)
        nano_control.Current.GainSet(channel)
        nano_control.ZController.SetpntSet(scan_current*1e-9)
        nano_control.Bias.Set(scan_bias)
        nano_control.ZController.ZPosSet(start_z)           # Back to original height
        time.sleep(1)
        nano_control.ZController.OnOffSet(True)




def create_blob_detector(dark=True, min_area=400, max_area=10000, 
                        filter_circularity=True, min_circularity=0.75):
    """
    Detect blobs with OpenCV SimpleBlobDetector.
      - gray: single-channel uint8 image
      - dark=True -> detect dark blobs; False -> detect bright blobs
    Returns: list of (x, y, radius, response)
    """
    params = cv2.SimpleBlobDetector_Params()
    params.filterByArea = True
    params.minArea = min_area
    params.maxArea = max_area
    params.filterByColor = True
    params.blobColor = 0 if dark else 255
    if filter_circularity:
        params.filterByCircularity = True
        params.minCircularity = min_circularity
    # disable other filters by default
    params.filterByConvexity = False
    # params.filterByInertia = False
    params.thresholdStep = 5

    ver = cv2.__version__.split('.')
    detector = None
    if int(ver[0]) < 3:
        detector = cv2.SimpleBlobDetector(params)
    else:
        detector = cv2.SimpleBlobDetector_create(params)

    return detector

def plot_blob_detections(image):

    pred_im = cv2.GaussianBlur(image, (7, 7), 0)
    detector_dark = create_blob_detector()
    keypoints_dark = detector_dark.detect(pred_im)
    detector_light = create_blob_detector(dark=False)
    keypoints_light = detector_light.detect(pred_im)
    output = cv2.drawKeypoints(image, keypoints_dark, np.array([]), (0, 0, 255),
                            cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS)
    output = cv2.drawKeypoints(output, keypoints_light, np.array([]), (255, 0, 0),
                            cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS)
    plt.imshow(output, cmap='gray')
    # plt.show()
    return keypoints_dark, keypoints_light



    






    

