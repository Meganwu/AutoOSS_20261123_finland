import os 
import matplotlib.pyplot as plt

def scan_region_params_update(nano_control, scan_action, scan_params_default, scan_center=None, scan_size=None, keep=False):

    # keep the params the same as that before manipulations

    x, y, w, h, angle = nano_control.Scan.FrameGet()
    x_nm, y_nm, w_nm, h_nm, angle = x*1e9, y*1e9, w*1e9, h*1e9, angle
    print(x_nm, y_nm, w_nm, h_nm, angle)

    if keep:
        scan_action.update_params(params_dict=scan_params_default)
        scan_action.Scan_center_x, scan_action.Scan_center_y, scan_action.Scan_size_w, scan_action.Scan_size_h=x_nm, y_nm, w_nm, h_nm
    else:
        scan_action.update_params(params_dict=scan_params_default)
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
