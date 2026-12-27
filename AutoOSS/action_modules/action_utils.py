import os 
import time
import matplotlib.pyplot as plt
from AutoOSS.action_modules.default_action_params import common_params

def scan_region_params_update(scan_action, scan_params=None, scan_center=None, scan_size=None, keep=False):

    # keep the params the same as that before manipulations

    x, y, w, h, angle = scan_action.nano_control.Scan.FrameGet()
    x_nm, y_nm, w_nm, h_nm, angle = x*1e9, y*1e9, w*1e9, h*1e9, angle
    print(x_nm, y_nm, w_nm, h_nm, angle)

    if scan_params is not None:
        scan_action.update_params(params_dict=scan_params)

    if keep:
        scan_action.Scan_center_x, scan_action.Scan_center_y, scan_action.Scan_size_w, scan_action.Scan_size_h=x_nm, y_nm, w_nm, h_nm

    if scan_center is not None:
        scan_action.Scan_center_x, scan_action.Scan_center_y=scan_center[0], scan_center[1]
    if scan_size is not None:
        scan_action.Scan_size_w, scan_action.Scan_size_h=scan_size[0], scan_size[1]



def scan_evaluate_detect(scan_action, save_folder=None, id_save_name=None, mol_area_limit=[0.3, 2], img_show=True, img_save=True):

        scan_action.perform_single_scan()
        scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}.pkl'))
        mol_candidates, mol_obs, mol_candidates_obs=scan_action.detect_molecules_from_contours(channel=30, mol_area_limit=mol_area_limit, mode='large', gradient=True)
        if save_folder is None:
            save_folder=os.getcwd()
        if id_save_name is None:
            id_save_name='scan_evaluate_detect_test'
        if img_save:
            plt.savefig(os.path.join(save_folder, f'{id_save_name}.png'), bbox_inches='tight', dpi=300)
        if img_show:
            plt.show()

        return mol_candidates, mol_obs, mol_candidates_obs


def get_action_params(all_params, action, params=None, **kwargs):
    '''Defaults of one action, e.g. move_params['height_search'], updated with params and kwargs.'''
    params = {**(params or {}), **kwargs}
    unknown = set(params) - set(all_params[action])
    if unknown:                      # a typo must not silently fall back to the default
        raise KeyError(f'Unknown parameters for {action}: {sorted(unknown)}')
    return {**all_params[action], **params}


def change_calibration(nano_control, params=None, **kwargs):
    """
    Change the calibration parameter safely when the current needs to be above 10^9 (channel 13, default params for scanning).

    Parameters:
    - nano_control: The nano control object to interact with the hardware.
    - channel (int): The channel number for which the calibration is to be changed (default is 13 for scanning and 11 for manipulation).
    - params / keywords: see common_params['calibration'] in default_action_params.py
    - mode (str): 'operate' (gain for high current), 'recover' (gain for scanning, keep the bias, feedback stays off) or 'scan' (gain for scanning, scan_bias, feedback on).
    - offset_7 (float): The offset for channel 7 (default is 0.0396 nA).
    - change_gain_height (float): The height change to apply (in nm).
    - change_gain_current (float): The current setpoint to apply (in nA). If None, defaults are used based on mode.
    - calib_bias (float): The bias voltage to use during calibration change (default is 1.0 V).
    - scan_bias (float): The bias voltage to use during scanning (default is 1.0 V).
    - scan_current (float): The current setpoint to use during scanning (in nA).
    - wait_time (float): The time to wait after changing calibration (in seconds, default is 1.0).

    Returns:
    None
    """
    p = get_action_params(common_params, 'calibration', params, **kwargs)
    channel, mode, offset_7, calib_bias = p['channel'], p['mode'], p['offset_7'], p['calib_bias']
    scan_bias, scan_current = p['scan_bias'], p['scan_current']
    change_gain_height, change_gain_current = p['change_gain_height'], p['change_gain_current']
    wait_time = p['wait_time']

    # Back to manipulate Gain
    if mode not in ('operate', 'recover', 'scan'):      # check before the tip is lifted
        raise ValueError(f"Wrong calibration mode: {mode} (use 'operate', 'recover' or 'scan')")

    bias_now=nano_control.Bias.Get()

    nano_control.ZController.OnOffSet(False)
    time.sleep(wait_time)

    start_z=nano_control.ZController.ZPosGet()

    print(f"Current bias: {bias_now} V, height: {start_z*1e9} nm before changing calibration")

    z_value=start_z+change_gain_height*1e-9
    nano_control.ZController.ZPosSet(z_value)
    time.sleep(wait_time)

    if mode=='operate':
        if channel is None:
            channel=11
        nano_control.Bias.Set(calib_bias)
        time.sleep(wait_time)
        nano_control.Current.GainSet(channel)
        nano_control.ZController.SetpntSet(change_gain_current*1e-9)
        nano_control.Bias.Set(bias_now)
        nano_control.ZController.ZPosSet(start_z)           # Back to original height
        calib_factor, calib_offset=nano_control.Current.CalibrGet()
        nano_control.Current.CalibrSet(calib_factor, offset_7*1e-9)
        time.sleep(wait_time)

        print(f"Current bias: {bias_now} V, height: {nano_control.ZController.ZPosGet() *1e9} nm before changing calibration")

    elif mode=='recover':
        if channel is None:
            channel=13
        nano_control.Bias.Set(calib_bias)
        time.sleep(wait_time)
        nano_control.Current.GainSet(channel)
        nano_control.ZController.SetpntSet(scan_current*1e-9)
        nano_control.Bias.Set(bias_now)
        nano_control.ZController.ZPosSet(start_z)           # Back to original height
        time.sleep(wait_time)

        print(f"Current bias: {bias_now} V, height: {nano_control.ZController.ZPosGet() *1e9} nm before changing calibration")

    elif mode=='scan':
        if channel is None:
            channel=13
        nano_control.Bias.Set(calib_bias)
        time.sleep(wait_time)
        nano_control.Current.GainSet(channel)
        nano_control.ZController.SetpntSet(scan_current*1e-9)
        nano_control.Bias.Set(scan_bias)
        nano_control.ZController.ZPosSet(start_z)           # Back to original height
        time.sleep(wait_time)
        nano_control.ZController.OnOffSet(True)
