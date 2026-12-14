import sys
import numpy as np
import pandas as pd
import time
from collections import namedtuple
import os
os.environ['KMP_DUPLICATE_LIB_OK']='True'

from scipy.spatial.distance import cdist as cdist
import numpy as np
from scipy.optimize import linear_sum_assignment
import matplotlib.pyplot as plt
from AutoOSS.action_modules.assem_module.path_planning import astar_fast, rrt_star, rrt

from AutoOSS.action_modules.assem_module.assign_utils import *
from .move_utils import perform_move_action

    


def update_mols_category(all_mols_nm, design_mols_nm, dist_threshold=1.0):
    remaining_mols = []
    targets_done = []
    remaining_targets = []
    for i in range(len(all_mols_nm)):
        dist_min_mol_to_goal = cdist([all_mols_nm[i]], design_mols_nm).min()
        #print(i, dist_min_mol_to_goal)
        if dist_min_mol_to_goal >= dist_threshold:
            remaining_mols.append(list(all_mols_nm[i]))

            
    remaining_targets = []
    for j in range(len(design_mols_nm)):
        dist_min_goal_to_mol = cdist([design_mols_nm[j]], all_mols_nm).min()
        #print(i, dist_min_goal_to_mol)
        if dist_min_goal_to_mol >= dist_threshold:
            remaining_targets.append(list(design_mols_nm[j]))  
            
        else:
            targets_done.append(design_mols_nm[j].tolist())
            
                
            
    if len(remaining_mols) >0 and  (len(remaining_targets) >0):        
        selected_mols, selected_targets, _, _,_ , _ = assignment(remaining_mols, remaining_targets)
        atoms_assigned_order, design_assigned_order, _, _,_ , _ = assignment(selected_mols, selected_targets)
        static_obs= [i.tolist() for i in all_mols_nm if i.tolist() not in selected_mols.tolist()]
        
    
        print('targets_done:', targets_done)
        
        
        return remaining_mols, remaining_targets, targets_done, atoms_assigned_order, design_assigned_order, static_obs




# def perform_move_action(nano_control, move_tip_start_x, move_tip_start_y, move_tip_end_x, move_tip_end_y, dy_obs, remaining_mols, targets_done, save_suffix, i):


#     start=[move_tip_start_x, move_tip_start_y]
#     goal=[move_tip_end_x, move_tip_end_y]
    
    
    
#     rrt_path=rrt(start,
#                 goal,
#                 dy_obs,
#                 step_size=5,
#                 max_iter=3000)
    
#     rrt_path= rrt_path.tolist()+[goal]
#     rrt_path=np.array(rrt_path)
    

    
    
#     plt.scatter(rrt_path[:,0], rrt_path[:,1], s=10)
#     plt.plot(rrt_path[:,0], rrt_path[:,1], linewidth=1, label='RRT Path')


#     plt.scatter(start[0], start[1], color='green', s=200,label='Start')
#     plt.scatter(goal[0], goal[1], color='red', s=200, label='Goal')
    
#     if len(remaining_mols) >0:
    
#         plt.scatter(np.array(remaining_mols)[:,0], np.array(remaining_mols)[:,1], c='blue')
        

    
#     if len(targets_done) >0:

#         plt.scatter(np.array(targets_done)[:,0], np.array(targets_done)[:,1], c='red')

    
#     plt.savefig(f'move_path_{save_suffix}_{i}.png')
    
#     plt.show()
    
    
    
#     move_tip_start_x, move_tip_start_y = rrt_path[0][0], rrt_path[0][1]
#     move_current= 7   # in nA
#     move_speed= 4   # in nm/s
#     drop_current= 0.01  # in nA
#     scan_current= 0.02  # in nA
#     nano_control.ZController.OnOffSet(True)
#     nano_control.ZController.SetpntSet(scan_current*1e-9)
#     nano_control.FolMe.SpeedSet(move_speed*1e-9, False)
#     nano_control.FolMe.XYPosSet(move_tip_start_x*1e-9, move_tip_start_y*1e-9, Wait_end_of_move=True)
    
#     nano_control.ZController.SetpntSet(move_current*1e-9)

#     nano_control.FolMe.SpeedSet(move_speed*1e-9, True)

#     time.sleep(0.5)    
    
#     for move_step_id, move_point in enumerate(rrt_path[1:]):
        
#         move_tip_end_x, move_tip_end_y = rrt_path[move_step_id + 1][0], rrt_path[move_step_id + 1][1]
    



#         nano_control.FolMe.XYPosSet(move_tip_end_x*1e-9, move_tip_end_y*1e-9, Wait_end_of_move=True)



#         channel_indexes, data = nano_control.TipRec.DataGet()
        
    

#     nano_control.ZController.SetpntSet(drop_current*1e-9)
#     time.sleep(1)

#     nano_control.ZController.SetpntSet(scan_current*1e-9)
#     nano_control.FolMe.SpeedSet(move_speed*1e-9, False)
    
    
    
    
def obstacle_region(obs_start, region=[[119, 131], [109, 171]], margin=5):
    """
    Determine the obstacle region between start and goal positions.
    
    Parameters:
    start (array-like): Starting position [x, y].
    goal (array-like): Goal position [x, y].
    obs_all (array-like): Array of obstacle positions [[x1, y1], [x2, y2], ...].
    clearance (float): Minimum distance to consider as an obstacle.
    
    Returns:
    list: List of obstacles within the region.
    """
    obs_start=np.array([obs_start])
    region=np.array(region)
    nearest_point_id = np.argmin(cdist(obs_start, region))
    selected_region_center = region[nearest_point_id]
    obs_move_target=[selected_region_center[0]+np.random.uniform(-margin, margin), selected_region_center[1]+np.random.uniform(-margin, margin)]
    return obs_move_target

    
    
def check_and_move_obs_on_target(mol_obs, design_mols_nm, mol_candidates, dist_threshold=10.0, obs_move_region=[[-60, -110], [-60, -140]], action=True):
    """
    Check if any obstacle molecules are within a certain distance of the design molecules
    and move them to a specified obstacle region if they are.
    
    Parameters:
    mol_obs (array-like): Array of obstacle molecule positions [[x1, y1], [x2, y2], ...].
    design_mols_nm (array-like): Array of design molecule positions [[x1, y1], [x2, y2], ...].
    mol_candidates (array-like): Array of all molecule positions [[x1, y1], [x2, y2], ...].
    dist_threshold (float): Distance threshold to consider for moving obstacles.
    
    Returns:
    None
    """

    mol_ini_obs_pos=np.array(mol_obs)

    cdist_matrix=cdist(mol_ini_obs_pos, design_mols_nm)

    obs_move_idxs=np.where(cdist_matrix.min(axis=1)<dist_threshold)[0].tolist()
    
    if len(obs_move_idxs)==0:
        print('No obstacle molecules in designed positions need to be moved.')
        return True

    else:
        print(f'Obstacle molecules to be moved at indices: {obs_move_idxs}')
        
        if action==True:

            for  obs_idx in obs_move_idxs:
                obs_start=mol_obs[obs_idx]
                obs_move_target=obstacle_region(obs_start, region=obs_move_region, margin=5)
                mol_candidates_r=[5 for i in range(len(mol_candidates))]
                mol_candidates_obs=[[mol_candidates[i][0], mol_candidates[i][1], mol_candidates_r[i]] for i in range(len(mol_candidates))]

                perform_move_action(obs_start[0], obs_start[1], obs_move_target[0], obs_move_target[1], mol_candidates_obs, [], [], 'obs_move', obs_idx)
            
        return False
             
            
def check_tip_state(scan_action, scan_params_check_tip,check_tip_region=[[-50, -150], [-30, -120]]):
    """
    Check the tip state and return True if the tip is in good condition, otherwise False.
    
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
    mol_candidates, mol_obs, mol_candidates_obs = scan_action.detect_molecules(channel=0, mol_area_limit=[0.5, 5], pixels=256)
    if len(mol_candidates)==1:
        tip_good=True
        print('Tip is in good condition.')
    else:
        tip_good=False
        print('Tip is bad, needs to be changed or conditioned.')
    
    return tip_good    