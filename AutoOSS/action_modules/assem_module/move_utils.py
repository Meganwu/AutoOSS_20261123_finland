from .assem_utils import *
from .assign_utils import *
from .path_planning import *
import numpy as np
import matplotlib.pyplot as plt
from AutoOSS.action_modules.default_action_params import assem_params
from AutoOSS.action_modules.action_utils import get_action_params




def perform_move_action(nano_control, move_tip_start_x, move_tip_start_y, move_tip_end_x, move_tip_end_y, dy_obs, remaining_mols, targets_done, save_suffix=None, i=None, no_rrt=False, params=None, **kwargs):

    p = get_action_params(assem_params, 'move', params, **kwargs)



    start=[move_tip_start_x, move_tip_start_y]
    goal=[move_tip_end_x, move_tip_end_y]
    
    
    if no_rrt==True:
        rrt_path=np.array([start, goal])
    else:
        for attempt in range(3):
          
            rrt_path=rrt(start,
                        goal,
                        dy_obs,
                        step_size=3-attempt,
                        max_iter=5000)
            if len(rrt_path)>1:
                break
            else:
                print(f'RRT failed to find a path on attempt {attempt+1}. Retrying...')
                time.sleep(1)

    
    rrt_path= rrt_path.tolist()+[goal]
    rrt_path=np.array(rrt_path)
    

    
    
    plt.scatter(rrt_path[:,0], rrt_path[:,1], s=10)
    plt.plot(rrt_path[:,0], rrt_path[:,1], linewidth=1, label='RRT Path')


    plt.scatter(start[0], start[1], color='green', s=200,label='Start')
    plt.scatter(goal[0], goal[1], color='red', s=200, label='Goal')
    if len(dy_obs) >0:
        plt.scatter(np.array(dy_obs)[:,0], np.array(dy_obs)[:,1], c='orange', s=100,label='Obstacles')
    
    if len(remaining_mols) >0:
    
        plt.scatter(np.array(remaining_mols)[:,0], np.array(remaining_mols)[:,1], c='blue')
        

    
    if len(targets_done) >0:

        plt.scatter(np.array(targets_done)[:,0], np.array(targets_done)[:,1], c='red')

    
    # plt.savefig(f'move_path_{save_suffix}_{i}.png')
    
    # plt.show()
    
    
    
    move_tip_start_x, move_tip_start_y = rrt_path[0][0], rrt_path[0][1]
    move_bias= p['move_bias']   # in V
    move_current= p['move_current']   # in nA
    move_speed= p['move_speed']   # in nm/s
    drop_current= p['drop_current']   # in nA
    scan_current= p['scan_current']   # in nA
    scan_bias= p['scan_bias']   # in V
    nano_control.ZController.OnOffSet(True)
    nano_control.ZController.SetpntSet(scan_current*1e-9)
    nano_control.FolMe.SpeedSet(move_speed*1e-9, False)
    nano_control.FolMe.XYPosSet(move_tip_start_x*1e-9, move_tip_start_y*1e-9, Wait_end_of_move=True)
    nano_control.Bias.Set(move_bias)
    nano_control.ZController.SetpntSet(move_current*1e-9)

    nano_control.FolMe.SpeedSet(move_speed*1e-9, True)

    time.sleep(0.5)    
    
    for move_step_id, move_point in enumerate(rrt_path[1:]):
        
        move_tip_end_x, move_tip_end_y = rrt_path[move_step_id + 1][0], rrt_path[move_step_id + 1][1]
    



        nano_control.FolMe.XYPosSet(move_tip_end_x*1e-9, move_tip_end_y*1e-9, Wait_end_of_move=True)



        channel_indexes, data = nano_control.TipRec.DataGet()
        
    

    nano_control.ZController.SetpntSet(drop_current*1e-9)
    time.sleep(1)

    nano_control.ZController.SetpntSet(scan_current*1e-9)
    nano_control.Bias.Set(scan_bias)
    time.sleep(1)
    nano_control.FolMe.SpeedSet(move_speed*1e-9, False)