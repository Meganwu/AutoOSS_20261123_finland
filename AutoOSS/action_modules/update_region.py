import numpy as np
from .scan_utils import *

class GridScan:
    '''A class to generate grid scan bounds in a specified area.'''
    def __init__(self, bound=(0, 100, 0, 100), scan_size_w=10, scan_size_h=10):
        self.bound = bound
        self.scan_size_w = scan_size_w
        self.scan_size_h = scan_size_h

        self.cols_num = int((bound[1] - bound[0]) // self.scan_size_w)   # int: range() needs it
        self.rows_num = int((bound[3] - bound[2]) // self.scan_size_h)

        self.order = self._make_order()
        self.id = 0

    def _make_order(self):
        order = []
        for col in range(self.cols_num):
            if col % 2 == 1:
                for row in range(self.rows_num):
                    order.append((col, row))
            else:
                for row in range(self.rows_num - 1, -1, -1):
                    order.append((col, row))
        return np.array(order)

    def next_id(self, id=None):
        if self.id >= len(self.order):
            raise StopIteration
        
        if id is not None:
            self.id = id

        col, row = self.order[self.id]
        self.id += 1
        return col, row

    def next_region(self, id=None, planning_region=False):
        col, row = self.next_id(id=id)
        region_x = self.bound[0] + col * self.scan_size_w
        region_y = self.bound[2] + (row+1) * self.scan_size_h

        if planning_region:

            self.region_ref_scan=[region_x, region_y]
            self.region_form_tip=[region_x-100, region_y]
            self.region_check_tip_IZ=[region_x-50, region_y]
            self.region_check_tip_dI_dV=[region_x-25, region_y]
            self.region_order_points=[self.region_ref_scan, self.region_form_tip, self.region_check_tip_IZ, self.region_check_tip_dI_dV]
        return region_x, region_y



    def reset(self):
        self.id = 0


class MolSearch():
    def __init__(self, nano_control, scan_action, next_region_generator, scan_params_large, mol_area_limit):
        self.next_region_generator=next_region_generator
        self.scan_action=scan_action
        self.nano_control=nano_control
        self.scan_params_large=scan_params_large
        self.mol_area_limit=mol_area_limit
        self.all_mol_pos=[]
        
    def update_next_mol_pos(self, on_scan=None, on_detect=None):
        if len(self.all_mol_pos)>0:
                pass
        else:
                self.all_mol_pos=self.look_for_new_mol(on_scan=on_scan, on_detect=on_detect)

        self.next_mol_pos=self.all_mol_pos[0]
        self.all_mol_pos=self.all_mol_pos[1:]
        return self.next_mol_pos

          
    def look_for_new_mol(self, look_for_num_max=5, on_scan=None, on_detect=None):
        '''Scan grid regions with the large preset until molecules are found.

        on_scan(region) is called after each large scan, and
        on_detect(region, mol_candidates, mol_obs, mol_candidates_obs) after its
        detection, e.g. so a web page can show both images while searching.
        Either may raise to stop the search.'''
        exist_mol=False  
        look_for_num=0          
        while not exist_mol:
                scan_ref_region_x, scan_ref_region_y=self.next_region_generator.next_region()
                scan_ref_region=[scan_ref_region_x, scan_ref_region_y]
      
                scan_region_params_update(self.nano_control, self.scan_action, scan_params_default=self.scan_params_large, scan_center=scan_ref_region)
                self.scan_action.perform_single_scan()
                if on_scan is not None:
                        on_scan(scan_ref_region)
                mol_candidates, mol_obs, mol_candidates_obs=self.scan_action.detect_molecules_from_contours(channel=30, direction=1, mol_area_limit=self.mol_area_limit, mode='large', plot_img=False)
                self.all_mol_pos=mol_candidates.copy()
                if on_detect is not None:
                        on_detect(scan_ref_region, mol_candidates, mol_obs, mol_candidates_obs)
                else:
                        plt.show()

                if len(mol_candidates)>0:
                        print('Molecules detected.')
                        exist_mol=True

                else:
                        print('No molecules detected.')
                        look_for_num+=1
                        if look_for_num>=look_for_num_max:
                                exist_mol=True
                                print('No molecules detected after {} attempts. Stopping search.'.format(look_for_num_max))
        return self.all_mol_pos
              
                
   



# if __name__ == "__main__":
#     next_region_generator = GridScan(bound=(0, 100, 0, 100), scan_size=10)
#     for _ in range(10):
#         print(next_region_generator.next_region())

#     mol_area_limit=[3, 20]
#     mol_area_limit_small=[0.4, 3]

#     # next_region_generator = GridScan(bound=(30, 310, -380, -160), scan_size_w=10, scan_size_h=10)
#     next_region_generator = GridScan(bound=(-90, -50, 210, 250), scan_size_w=20, scan_size_h=20)
#     next_region_generator.reset()




#     find_new_mol=MolSearch(nano_control, scan_action, next_region_generator, scan_params_large, mol_area_limit)


#     for i in range(10):

#         mol_pos=find_new_mol.update_next_mol_pos()

#         scan_region_params_update(nano_control, scan_action, scan_params_default=scan_params_small, scan_center=mol_pos)
#         scan_action.perform_single_scan()
#         scan_action.get_scan_img()