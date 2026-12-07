from .scan_utils import scan_region_params_update, scan_evaluate_detect
from .property_measure_module import *
import matplotlib.pyplot as plt
import os



def form_check_tip_full(nano_control, scan_action, scan_params_large, save_folder, id_save_name, form_tip_height_num=50, scan_initial_img=False, scan_ref_region=None, form_tip_region=None, check_tip_IZ_region=None, check_tip_dI_dV_region=None, scan_form_img=False, scan_IZ_img=False, scan_dI_dV_img=False):
        
        num_panels=11
        plt.figure(figsize=(45, 5))
        
        plt.subplot(1, num_panels,1)
        scan_region_params_update(nano_control, scan_action, scan_params_large, scan_center=[scan_ref_region[0], scan_ref_region[1]])
        if scan_initial_img:
                scan_action.perform_single_scan()
        # scan_evaluate_detect(scan_action, save_folder=save_folder, id_save_name=rf'{id_save_name}_scan_form_after', mol_area_limit=[0.6, 2], img_show=False, img_save=False)

        scan_action.get_scan_img()
        scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}_scan_large_initial.pkl'))
        plt.title(f'Initial_scan')


        if scan_form_img:
                plt.subplot(1, num_panels,2)
                scan_region_params_update(nano_control, scan_action, scan_params_large, scan_center=[form_tip_region[0], form_tip_region[1]])
                scan_action.perform_single_scan()
                scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}_scan_form_before.pkl'))
                plt.title(f'Before_form')


        if form_tip_region is not None:        

                plt.subplot(1, num_panels,3)
                data_IZ_indent, data_IZ_retract=tip_form_indent(nano_control, move_height_num=form_tip_height_num, interval=0.01, tip_form_len_nm = 5, scan_bias=0.1, save_name=os.path.join(save_folder, f'{id_save_name}'), tip_form_region_candidates = [form_tip_region])
                
        if scan_form_img:
                plt.subplot(1, num_panels,4)
                scan_region_params_update(nano_control, scan_action, scan_params_large, scan_center=[form_tip_region[0], form_tip_region[1]])
                scan_action.perform_single_scan()
                scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}_scan_form_after.pkl'))
                plt.title(f'After_form')

        if scan_IZ_img:

                plt.subplot(1, num_panels,5)
                scan_region_params_update(nano_control, scan_action, scan_params_large, scan_center=[check_tip_IZ_region[0], check_tip_IZ_region[1]])
                scan_action.perform_single_scan()
                scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}_scan_IZ_before.pkl'))
                plt.title(f'IZ_check_before')

        if check_tip_IZ_region is not None:

                plt.subplot(1, num_panels, 6)
                data_IZ_indent, data_IZ_retract=test_I_Z(nano_control, ref_point=[check_tip_IZ_region[0], check_tip_IZ_region[1]], save_name=os.path.join(save_folder, f'{id_save_name}_IZ'))

        if scan_IZ_img:
                plt.subplot(1, num_panels,7)
                scan_region_params_update(nano_control, scan_action, scan_params_large, scan_center=[check_tip_IZ_region[0], check_tip_IZ_region[1]])
                scan_action.perform_single_scan()
                scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}_scan_IZ_after.pkl'))
                plt.title(f'IZ_check_after')


        if scan_dI_dV_img:
                plt.subplot(1, num_panels,8)
                scan_region_params_update(nano_control, scan_action, scan_params_large, scan_center=[check_tip_dI_dV_region[0], check_tip_dI_dV_region[1]])
                scan_action.perform_single_scan()
                scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}_scan_dI_dV_before.pkl'))
                plt.title(f'dI_dV_check_before')

        if check_tip_dI_dV_region is not None:


                plt.subplot(1, num_panels, 9)
                test_dI_dV(nano_control, ref_point=[check_tip_dI_dV_region[0], check_tip_dI_dV_region[1]], save_name=os.path.join(save_folder, f'{id_save_name}_dI_dV'))
                plt.title(f'dI_dV_check')


        if scan_dI_dV_img:
                plt.subplot(1, num_panels,10)
                scan_region_params_update(nano_control, scan_action, scan_params_large, scan_center=[check_tip_dI_dV_region[0], check_tip_dI_dV_region[1]])
                scan_action.perform_single_scan()
                scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}_scan_dI_dV_after.pkl'))
                plt.title(f'dI_dV_check_after')


        plt.subplot(1, num_panels, 11)
        scan_region_params_update(nano_control, scan_action, scan_params_large, scan_center=[scan_ref_region[0], scan_ref_region[1]])
        scan_action.perform_single_scan()
        scan_action.save_scan_info(save_name=os.path.join(save_folder, f'{id_save_name}_scan_large_end.pkl'))
        plt.title(f'End_scan')


        plt.subplots_adjust(wspace=0.4)
        plt.savefig(os.path.join(save_folder, f'{id_save_name}_{form_tip_height_num}_eval_large_all.png'), bbox_inches='tight', dpi=300)
        plt.show()








        