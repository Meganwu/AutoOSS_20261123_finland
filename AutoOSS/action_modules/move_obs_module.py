from scipy.spatial.distance import cdist
import numpy as np
from AutoOSS.action_modules.assem_module.assign_utils import assignment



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
    

def obstacle_region(obs_start, region=[[119, 131], [109, 171]], margin=5):
    """
    
    Determine the obstacle region between start and predefined obstacle regions.
    
    Parameters:
    obs_start (array-like): Starting position [x, y].
    region (array-like): List of predefined obstacle region centers [[x1, y1], [x2, y2], ...].
    margin (float): Margin to add randomness around the selected region center.
    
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
             
            



def check_obs_all(x_nm, y_nm, w_nm, h_nm, design_mols_nm, mol_candidates, mol_obs, mol_candidates_obs, dist_threshold=10.0, form_tip_region=None, check_tip_region=None):
    """
    Check if any obstacle molecules are within a certain distance of the design molecules.
    
    Parameters:
    mol_obs (array-like): Array of obstacle molecule positions [[x1, y1], [x2, y2], ...].
    design_mols_nm (array-like): Array of design molecule positions [[x1, y1], [x2, y2], ...].
    dist_threshold (float): Distance threshold to consider for moving obstacles.
    
    Returns:
    bool: True if no obstacles are within the threshold, False otherwise.
    """



    if form_tip_region is None:
        form_tip_region=[[x_nm+w_nm*3, y_nm+h_nm/2], [x_nm+w_nm*3, y_nm-h_nm/2]]
    #check_tip_region=[[x_nm-w_nm*2, y_nm], [x_nm-w_nm*2, y_nm], [x_nm, y_nm+h_nm*2], [x_nm, y_nm -h_nm*2]]

    if check_tip_region is None:
        check_tip_region=   [[-108.45, -11.35], [-82.84, -9.16], [-88.18, -6.93], [-75.8, -5.52], [-68.02, -2.99], [-91.86, -2.68], [-85.2, -1.19], [-101.89, 5.07], [-91.01, 12.35], [-81.96, 12.52], [-66.47, 17.53], [-81.04, 22.51], [-86.47, 28.5], [-109.64, 36.93]]
    obs_move_region=[[x_nm-w_nm*0.75, y_nm-h_nm/2], [x_nm-w_nm*0.75, y_nm+h_nm/2]]



    move_obs_first=check_and_move_obs_on_target(mol_obs, design_mols_nm, mol_candidates, dist_threshold=10.0, obs_move_region=obs_move_region, action=True)

    while move_obs_first==False:        
        tip_state=False

        while tip_state==False:
            tip_form_region(nano_control, tip_form_z_range = [-0.9, -1.2], tip_form_len_nm = 10, tip_form_region_candidates = form_tip_region)
            tip_state=check_tip_state(scan_params_check_tip, check_tip_region=check_tip_region)
            
            
        scan_params_large['Scan_center_x']=x_nm
        scan_params_large['Scan_center_y']=y_nm

        scan_params_large['Scan_size_w']=w_nm
        scan_params_large['Scan_size_h']=h_nm


        scan_action.update_params(params_dict=scan_params_large)
        scan_action.perform_single_scan()
        
        
        mol_candidates, mol_obs, mol_candidates_obs=scan_action.detect_molecules(channel=30, mol_area_limit=mol_area_limit, pixels=256, from_points=True, gradient=False)
        
        if len(mol_obs)>0:
            move_obs_first=check_and_move_obs_on_target(mol_obs, design_mols_nm, mol_candidates, dist_threshold=10.0, obs_move_region=obs_move_region, action=True)
        else:
            move_obs_first=True
        
    return mol_candidates, mol_obs, mol_candidates_obs
    
    
    
        
        
    

    
    