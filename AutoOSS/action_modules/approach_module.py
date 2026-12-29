import sys
import numpy as np
import pandas as pd
import time
from collections import namedtuple
import os
os.environ['KMP_DUPLICATE_LIB_OK']='True'
from matplotlib import pyplot as plt, patches





from AutoOSS.rl_modules_tipform.sac_agent import *

from AutoOSS.rl_modules_tipform.sac_agent import sac_agent
from AutoOSS.env_modules.episode_memory import Episode_Memory
from AutoOSS.rl_modules_tipform.replay_memory import HerReplayMemory



from scipy.spatial import distance


import sys
import numpy as np
import pandas as pd
import time
from collections import namedtuple
import os
os.environ['KMP_DUPLICATE_LIB_OK']='True'
from matplotlib import pyplot as plt, patches




from AutoOSS.action_modules.action_utils import *
from AutoOSS.action_modules.update_region import *
from test_param import *
from AutoOSS.action_modules.default_action_params import approach_params, img_params
from AutoOSS.action_modules.form_evaluate_tip import *
from AutoOSS.action_modules.property_measure_module import *


from tqdm import tqdm
from AutoOSS.img_modules.img_evaluator import *
from AutoOSS.utils.extract_img_from_sxm import *





MOTOR_DIRECTIONS = ('X+', 'X-', 'Y+', 'Y-', 'Z+', 'Z-')


def wait_or_stop(seconds, should_stop=None):
    '''Wait; return True as soon as should_stop() is True (e.g. the Stop button of the web page).'''
    if should_stop is None:
        time.sleep(seconds)
        return False
    end = time.time() + seconds
    while time.time() < end and not should_stop():
        time.sleep(0.2)
    return should_stop()


def Update_approach(nano_control, params=None, should_stop=None, **kwargs):
    '''Retract the tip, move to a new area and move back towards the surface with the coarse motor.
    should_stop: optional function, the motor stops when it returns True.'''
    p = get_action_params(approach_params, 'update_approach', params, **kwargs)

    # check every move before the motor starts
    for direction, steps, repeat in [*p['retract_moves'], *p['approach_moves']]:
        if direction not in MOTOR_DIRECTIONS or not 0 < steps <= 65535 or repeat < 0:
            raise ValueError(f'Wrong motor move: {(direction, steps, repeat)}')

    def motor_move(moves_seq):
        for direction, steps, repeat in moves_seq:
            for _ in range(repeat):
                if should_stop is not None and should_stop():
                    return
                nano_control.Motor.StartMove(direction=direction, steps=steps, group=p['motor_group'], wait_until_finished=False)
                if wait_or_stop(p['motor_wait_time'], should_stop):
                    nano_control.Motor.StopMove()
                    return

    print('Start retracting tip from the sample surface')
    nano_control.ZController.OnOffSet(False)
    nano_control.ZController.Withdraw(wait_until_finished=True)
    time.sleep(p['motor_wait_time'])

    nano_control.Motor.FreqAmpSet(frequency=p['retract_freq'], amplitude=p['retract_amp'])
    motor_move(p['retract_moves'])
    print('Finished retracting tip from the sample surface')

    nano_control.Motor.FreqAmpSet(frequency=p['approach_freq'], amplitude=p['approach_amp'])
    motor_move(p['approach_moves'])
    nano_control.Motor.StopMove()


def Auto_approach(nano_control, params=None, should_stop=None, **kwargs):
    '''Run the Nanonis auto approach, then set the normal scanning setpoint and gain.
    should_stop: optional function, the auto approach is switched off when it returns True.'''
    p = get_action_params(approach_params, 'auto_approach', params, **kwargs)
    print('Auto Approaching')

    p_gain, time_constant, i_gain = nano_control.ZController.GainGet()
    print(f'ScanningCurrent gains: P: {p_gain}, I: {i_gain}, Time Constant: {time_constant}')

    nano_control.ZController.SetpntSet(p['setpoint_approach']*1e-9)      # nA to A
    nano_control.ZController.GainSet(p['p_gain_approach']*1e-9, time_constant)

    nano_control.AutoApproach.OnOffSet(on_off=True)
    on_off_approach = nano_control.AutoApproach.OnOffGet()
    print('on_off_approach:', on_off_approach)
    time_approach_total = 0
    while on_off_approach:
        on_off_approach = nano_control.AutoApproach.OnOffGet()
        print('on_off_approach:', on_off_approach)
        if wait_or_stop(p['check_interval'], should_stop):
            nano_control.AutoApproach.OnOffSet(on_off=False)
            print('Auto approach stopped')
            break
        time_approach_total += p['check_interval']
        if time_approach_total > p['max_approach_time']:
            print('Auto approach takes too long, please check the tip and sample surface')
            break
    print(f'Auto approach finished, it takes {time_approach_total} seconds')

    nano_control.ZController.SetpntSet(p['setpoint_normal']*1e-9)
    nano_control.ZController.GainSet(p['p_gain_normal']*1e-9, time_constant)



def Search_approach(scan_action, params=None, scan_params=scan_params_large, **kwargs):
    '''Scan the search area region by region and show the terraces of each image.'''
    p = get_action_params(approach_params, 'search_approach', params, **kwargs)
    next_region_generator = GridScan(bound=p['search_bound'], scan_size_w=p['search_size_w'], scan_size_h=p['search_size_h'])

    region_total=len(next_region_generator.order)
    episode_total=min(region_total, p['episode_total'] or region_total)

    for i_episode in range(episode_total):

            scan_ref_region_x, scan_ref_region_y=next_region_generator.next_region()

            scan_region_params_update(scan_action, scan_params=scan_params, scan_center=[scan_ref_region_x, scan_ref_region_y])
            scan_action.perform_single_scan()
            if i_episode==0:
                Smarttilt(scan_action, apply=True)
                scan_action.perform_single_scan()
            img=scan_action.get_scan_img()

            img_quality_score=img_all_evaluator(img, scan_center_x=scan_action.Scan_center_x, scan_center_y=scan_action.Scan_center_y, scan_size_w=scan_action.Scan_size_w, scan_size_h=scan_action.Scan_size_h, scan_angle=scan_action.Scan_angle)
            img_quality_score.score_img()
            plt.figure(figsize=(8, 3))
            plt.subplot(1, 2, 1)
            plt.imshow(img, cmap='gray')
            plt.subplot(1, 2, 2)
            terrace_labels=img_quality_score.img_global_prop.terrace_labels
            plot_terrace_labels(terrace_labels)
            plt.show()


def plot_terrace_labels(terrace_labels, extent=None, cmap='nipy_spectral'):
            if extent is not None:
                plt.imshow(terrace_labels, cmap=cmap, extent=extent, interpolation="nearest")
            else:
                plt.imshow(terrace_labels, cmap=cmap, interpolation="nearest")
            # label the terraces with their area
            for region_label in np.unique(terrace_labels):
                if region_label == 0:
                    continue
                region_mask = terrace_labels == region_label
                region_area = np.sum(region_mask)
                region_center = np.mean(np.argwhere(region_mask), axis=0)
                if extent is not None:
                    x_min, x_max, y_min, y_max = extent
                    region_center[0] = y_max - (y_max - y_min) * (region_center[0] + 0.5) / terrace_labels.shape[0]   # row 0 is at the top (y_max)
                    region_center[1] = x_min + (x_max - x_min) * (region_center[1] + 0.5) / terrace_labels.shape[1]
                plt.text(region_center[1], region_center[0], f'{region_area}', color='white', fontsize=16, ha='center', va='center') 



def fit_terrace_tilt(z, repeat=5):
    '''Slope (columns, rows) of the raw image z in m per pixel. One tilt for all terraces, so steps
    are not taken as tilt (img_global_property.remove_tilt). Returns None if no terrace is found.'''
    yy, xx = np.indices(z.shape)
    tilt = np.zeros(2)
    for _ in range(repeat):          # a strong tilt hides the steps: remove it and find the terraces again
        img_prop = img_global_property(z - tilt[0] * xx - tilt[1] * yy)
        img_prop.analyze(**img_params['analyze'])
        if not img_prop.terrace_labels.any():
            return None
        change = img_prop.tilt * 1e-9          # nm to m
        tilt = tilt + change
        if np.all(np.abs(change) * max(z.shape) < 1e-12):      # less than 1 pm across the image
            break
    return tilt


def Smarttilt(scan_action, apply=False):
    image = scan_action.nano_control.Scan.FrameDataGrab(30, 1)
    z = np.asarray(image[1], dtype=float)

    old_tilt_x, old_tilt_y = (
        scan_action.nano_control.Piezo.TiltGet()
    )
    _, _, width, height, _ = (
        scan_action.nano_control.Scan.FrameGet()
    )

    if z.ndim != 2 or z.size == 0:
        raise ValueError("The scan data must be a non-empty 2D array.")

    rows, cols = np.indices(z.shape)

    # Convert pixel positions to metres in scan-frame coordinates.
    x = (cols - (z.shape[1] - 1) / 2) * width / max(z.shape[1] - 1, 1)
    y = ((z.shape[0] - 1) / 2 - rows) * height / max(z.shape[0] - 1, 1)

    valid = np.isfinite(z)
    if valid.sum() < 3:
        raise ValueError("Not enough finite Z pixels to fit a plane.")

    # A partial scan can produce a poor estimate if valid pixels cover only
    # a narrow strip. Require coverage in both image directions.
    valid_rows, valid_cols = np.where(valid)
    row_coverage = np.ptp(valid_rows) / max(z.shape[0] - 1, 1)
    col_coverage = np.ptp(valid_cols) / max(z.shape[1] - 1, 1)
    if row_coverage < 0.05 or col_coverage < 0.05:
        raise ValueError(
            "Valid pixels do not cover enough of the frame for a reliable tilt estimate."
        )

    A = np.column_stack((
        x[valid],
        y[valid],
        np.ones(valid.sum()),
    ))
    coeffs, _, rank, _ = np.linalg.lstsq(A, z[valid], rcond=None)
    if rank < 3:
        raise ValueError("Valid pixels do not span both scan directions.")

    slope_x, slope_y = coeffs[:2]          # one plane through the whole image

    # Better: one tilt for all terraces, so steps are not taken as tilt
    tilt = fit_terrace_tilt(z)
    if tilt is None:
        print('Smarttilt: no terrace found, using one plane for the whole image')
    else:
        slope_x = tilt[0] * max(z.shape[1] - 1, 1) / width
        slope_y = -tilt[1] * max(z.shape[0] - 1, 1) / height       # rows go down, y goes up
    correct_tilt_x = np.degrees(np.arctan(slope_x))
    correct_tilt_y = np.degrees(np.arctan(slope_y))

    # Keep your proposed sign convention: subtract the measured slopes
    # from the currently configured correction.
    new_tilt_x = old_tilt_x + correct_tilt_x
    new_tilt_y = old_tilt_y + correct_tilt_y

    if apply:
        scan_action.nano_control.Piezo.TiltSet(new_tilt_x, new_tilt_y)

    print(
        "new tilt:", new_tilt_x, new_tilt_y,
        "old tilt:", old_tilt_x, old_tilt_y,
        "tilt correction:", correct_tilt_x, correct_tilt_y,
    )
    return new_tilt_x, new_tilt_y