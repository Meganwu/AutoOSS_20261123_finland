from .img_global_prop import *
from .img_attrib import *
import datetime
import os

from AutoOSS.action_modules.default_action_params import img_params

THRESHOLD = img_params['score']     # defaults in default_action_params.py


class img_all_evaluator:
    def __init__(self, img, scan_center_x=0, scan_center_y=0, scan_size_w=None, scan_size_h=None, scan_angle=0, mol_area_limit=None):
        self.img = img
        self.scan_center_x = scan_center_x
        self.scan_center_y = scan_center_y
        if scan_size_w is None:
            self.scan_size_w = img.shape[1]
        else:
            self.scan_size_w = scan_size_w
        if scan_size_h is None:
            self.scan_size_h = img.shape[0]
        else:
            self.scan_size_h = scan_size_h
        self.scan_angle = scan_angle
        self.mol_area_limit = img_params['molecules']['mol_area_limit'] if mol_area_limit is None else mol_area_limit


    def score_img(self):
        self.evaluate_img_global_prop()
        self.evaluate_img_mol_prop()
        # self.evaluate_img_mol_prop()
        if self.streak_amplitude > THRESHOLD['streak_amplitude']:
            self.tip_condition = 'bad'
        else:
            self.tip_condition = 'good'

        if (len(self.img_global_prop.terrace_heights_plane_corrected)>THRESHOLD['max_terraces_small']) and (self.scan_size_w<THRESHOLD['large_scan_size']):
            self.region_condition = 'bad'
        elif (len(self.img_global_prop.terrace_heights_plane_corrected)>THRESHOLD['max_terraces_large']) and (self.scan_size_w>=THRESHOLD['large_scan_size']):
            self.region_condition = 'bad'
        elif (self.img_global_prop.img_plane_corrected.max() - self.img_global_prop.img_plane_corrected.min()) < THRESHOLD['min_height_range']:
            self.region_condition = 'bad'
        else:
            self.region_condition = 'good'

        

    def evaluate_img_global_prop(self):
        self.img_global_prop = img_global_property(self.img, scan_center_x=self.scan_center_x, scan_center_y=self.scan_center_y, scan_size_w=self.scan_size_w, scan_size_h=self.scan_size_h, scan_angle=self.scan_angle)
        metrics = self.img_global_prop.analyze(**img_params['analyze'])

        for metric, value in metrics.items():
            setattr(self, metric, value)



    def evaluate_img_mol_prop(self, img=None):
        if img is None:
            self.evaluate_img_global_prop()
            img = self.img_global_prop.img_plane_corrected_gray

        self.img_mol_prop=mol_property(img, scan_center_x= self.scan_center_x, scan_center_y=self.scan_center_y, scan_size_w=self.scan_size_w, scan_size_h=self.scan_size_h, scan_angle=self.scan_angle)
        self.img_mol_prop.center_points_from_contour(mol_area_limit=self.mol_area_limit, mode=img_params['molecules']['mode'], gradient=img_params['molecules']['gradient'])
        return self.img_mol_prop.mol_candidates, self.img_mol_prop.mol_obs, self.img_mol_prop.mol_candidates_obs


    def evaluate_mol_terraces(self, mols_pos=None,
                                   ring_radius_px=None, gap_px=None):
        """Assign each molecule candidate to its surrounding terrace.
        mol_pos: list of molecule positions in nm, [[x1,y1],[x2,y2],...]
        ring_radius_px: radius of the ring in pixels
        gap_px: gap between the ring and the terrace in pixels
        """
        p = img_params['mol_terraces']
        ring_radius_px = p['ring_radius_px'] if ring_radius_px is None else ring_radius_px
        gap_px = p['gap_px'] if gap_px is None else gap_px
        self.evaluate_img_global_prop()
        if mols_pos is None:
            
            self.evaluate_img_mol_prop()
            mols_pos = self.img_mol_prop.mol_candidates
        results = []
        for pos in mols_pos:
            if len(pos) < 2:
                continue
            x_nm, y_nm = float(pos[0]), float(pos[1])
            terrace, fraction, px, py = self.img_global_prop.terrace_for_point_nm(
                x_nm, y_nm,
                ring_radius_px=ring_radius_px,
                gap_px=gap_px,
            )
            height_index = terrace - 1
            terrace_height = (
                float(self.img_global_prop.terrace_heights[height_index])
                if 0 <= height_index < len(self.img_global_prop.terrace_heights)
                else np.nan
            )
            terrace_height_plane_corrected = (
                float(self.img_global_prop.terrace_heights_plane_corrected[height_index])
                if 0 <= height_index < len(
                    self.img_global_prop.terrace_heights_plane_corrected
                )
                else np.nan
            )
            results.append({
                "x_nm": x_nm,
                "y_nm": y_nm,
                "px": px,
                "py": py,
                "terrace": terrace,
                "fraction": fraction,
                "terrace_height": terrace_height,
                "terrace_height_plane_corrected":
                    terrace_height_plane_corrected,
                "terrace_areas_nm2": self.img_global_prop.terrace_areas_nm2[height_index] if 0 <= height_index < len(self.img_global_prop.terrace_areas_nm2) else np.nan,
                "terrace_areas_fraction": self.img_global_prop.terrace_areas_fraction[height_index] if 0 <= height_index < len(self.img_global_prop.terrace_areas_fraction) else np.nan,
            })

        terrace_count = len(self.img_global_prop.terrace_areas_nm2)
        occupied_terraces = {
            result["terrace"]
            for result in results
            if 1 <= result["terrace"] <= terrace_count
        }
        for height_index in range(terrace_count):
            terrace = height_index + 1
            if terrace in occupied_terraces:
                continue
            results.append({
                "x_nm": np.nan,
                "y_nm": np.nan,
                "px": np.nan,
                "py": np.nan,
                "terrace": terrace,
                "fraction": np.nan,
                "terrace_height": (
                    float(self.img_global_prop.terrace_heights[height_index])
                    if height_index < len(self.img_global_prop.terrace_heights)
                    else np.nan
                ),
                "terrace_height_plane_corrected": (
                    float(
                        self.img_global_prop.terrace_heights_plane_corrected[
                            height_index
                        ]
                    )
                    if height_index < len(
                        self.img_global_prop.terrace_heights_plane_corrected
                    )
                    else np.nan
                ),
                "terrace_areas_nm2":
                    self.img_global_prop.terrace_areas_nm2[height_index],
                "terrace_areas_fraction": (
                    self.img_global_prop.terrace_areas_fraction[height_index]
                    if height_index < len(
                        self.img_global_prop.terrace_areas_fraction
                    )
                    else np.nan
                ),
            })
        results_df = pd.DataFrame(results)
        terrace_height_min = self.img_global_prop.terrace_heights_plane_corrected.min()
        results_df['terrace_height_plane_corrected_relative'] = results_df['terrace_height_plane_corrected'] - terrace_height_min
        results_df['substrate_class']=results_df['terrace_height_plane_corrected_relative'].apply(lambda x: 'au' if x < p['au_max_height'] else ('one_nacl' if (x < p['nacl_height'][1]) and (x >= p['nacl_height'][0]) else 'other'))
        return results_df



    def select_farthest_point_from_terrace(
        self, terrace_labels=None, label_id=None, point_num=10, point_dist_thres=10,
        obs_region=None, min_terrace_dist_nm=10, plot_show=False
    ):
        """Select well-separated points inside a terrace, away from its boundary.

        ``terraces_label`` is a 2D label image where 0 is not a terrace and
        positive values identify terraces. If ``label_id`` is supplied, points
        are selected inside that terrace; otherwise they are selected inside
        any terrace. Distance is measured from the nearest non-terrace pixel.
        ``point_dist_thres`` is the minimum spacing between returned points in
        pixels. The first point is deepest inside the terrace. Each next point
        maximizes its distance to the nearest already selected point while
        respecting this threshold.
        ``obs_region`` is a boolean mask of excluded pixels.

        Returns ``[(x_nm, y_nm), ...]``, ordered from the terrace interior's
        greatest boundary distance to least. Returns an empty list if no eligible
        pixel exists.
        """
        if terrace_labels is None:
            self.evaluate_img_global_prop()
            terrace_labels = self.img_global_prop.terrace_labels
        elif not hasattr(self, "img_global_prop"):
            # The global-property object provides scan geometry for nm conversion.
            self.evaluate_img_global_prop()

        labels = np.asarray(terrace_labels)
        if labels.ndim != 2:
            raise ValueError("terraces_label must be a 2D array")
        if labels.shape != self.img.shape[:2]:
            raise ValueError("terraces_label must have the same image shape as self.img")
        if point_num <= 0:
            return []
        if point_dist_thres < 0 or min_terrace_dist_nm < 0:
            raise ValueError(
                "point_dist_thres and min_terrace_dist_nm must be non-negative"
            )

        terrace_mask = labels == label_id if label_id is not None else labels > 0
        if not terrace_mask.any():
            return []

        gp = self.img_global_prop
        # EDT on the terrace mask gives each terrace pixel's distance to its
        # nearest outside pixel. Invert-mask EDT instead picks points outside
        # the requested terrace, which is not the intended sampling region.
        distance_nm = ndi.distance_transform_edt(
            terrace_mask, sampling=(gp.scan_unit_y, gp.scan_unit_x)
        )
        eligible = terrace_mask & (distance_nm > min_terrace_dist_nm)
        if obs_region is not None:
            obs_region = np.asarray(obs_region, dtype=bool)
            if obs_region.shape != labels.shape:
                raise ValueError("obs_region must have the same shape as terraces_label")
            eligible &= ~obs_region

        coords = np.argwhere(eligible)  # row, column
        if coords.size == 0:
            return []
        interior_distances = distance_nm[eligible]
        first_idx = int(np.argmax(interior_distances))
        selected_points_px = [tuple(map(int, coords[first_idx]))]
        min_dist_to_selected = np.hypot(
            coords[:, 0] - coords[first_idx, 0],
            coords[:, 1] - coords[first_idx, 1],
        )

        while len(selected_points_px) < point_num:
            available = min_dist_to_selected >= point_dist_thres
            if not np.any(available):
                break

            # Farthest-point sampling spreads selected points across the
            # eligible region instead of clustering them at equal boundary depths.
            candidate_indices = np.flatnonzero(available)
            next_idx = candidate_indices[np.argmax(min_dist_to_selected[available])]
            next_row, next_col = coords[next_idx]
            selected_points_px.append((int(next_row), int(next_col)))

            distance_to_new = np.hypot(
                coords[:, 0] - next_row,
                coords[:, 1] - next_col,
            )
            min_dist_to_selected = np.minimum(
                min_dist_to_selected, distance_to_new
            )


        
        selected_points_nm = [
            (gp.scan_bound[0] + col * gp.scan_unit_x,
             gp.scan_bound[3] - row * gp.scan_unit_y)
            for row, col in selected_points_px
        ]

        if plot_show:
            # plt.figure(figsize=(6, 6))
            plt.imshow(self.img_global_prop.img_plane_corrected_gray, extent=gp.scan_bound, cmap='gray')
            plt.imshow(terrace_mask, cmap='Reds', extent=gp.scan_bound, alpha=0.3)
            plt.scatter([p[0] for p in selected_points_nm],
                        [p[1] for p in selected_points_nm],
                        c='cyan', edgecolors='black', s=100, label='Selected')
            title = f'Terrace {label_id}' if label_id is not None else 'All terraces'
            plt.title(f'Selected Points Within {title}')
            plt.xlabel('X (nm)')
            plt.ylabel('Y (nm)')
            plt.legend()
            # plt.show()
        self.selected_points_px = selected_points_px
        self.selected_points_nm = selected_points_nm

        return selected_points_nm

    def determine_points_au_nacl(self, selection_mode='all', save_folder=None, save_name=None):
        plt.figure(figsize=(12, 6))
        plt.subplot(1, 2, 1)
        plt.imshow(self.img_global_prop.img_plane_corrected_gray,extent=self.img_global_prop.scan_bound, cmap='gray')
        plt.subplot(1, 2, 2)
        self.img_global_prop.plot_terrace_labels(cmap='nipy_spectral')
        plt.show()
        results_df=self.evaluate_mol_terraces()

        au_label_id=results_df['terrace'][results_df['substrate_class']=='au'].unique().tolist()[0]
        selected_points_on_au=self.select_farthest_point_from_terrace(terrace_labels=self.img_global_prop.terrace_labels,  label_id=au_label_id, plot_show=True, **img_params['points_au'])

        if save_name is None:
            save_name=rf'{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}'
        if save_folder is None:
            save_folder=rf'./scan_results/{save_name}'
            os.makedirs(save_folder, exist_ok=True)

        plt.savefig(f'{save_folder}/points_on_au_{save_name}_{au_label_id}.svg', dpi=300, bbox_inches='tight')
        plt.show()


        nacl_label_id_list=results_df['terrace'][results_df['substrate_class']=='one_nacl'].unique().tolist()
        if len(nacl_label_id_list)==0:
            print('No NaCl terrace detected.')
            return selected_points_on_au, []
        if selection_mode=='largest':
            select_region_largest_area_id=results_df[results_df['terrace'].isin(nacl_label_id_list)].sort_values(by='terrace_areas_nm2', ascending=False).reset_index().iloc[0]['terrace'].item()
            selected_points_on_nacl=self.select_farthest_point_from_terrace(terrace_labels=self.img_global_prop.terrace_labels,  label_id=select_region_largest_area_id, plot_show=True, **img_params['points_nacl'])
            plt.savefig(f'{save_folder}/points_on_nacl_{save_name}_{select_region_largest_area_id}.svg', dpi=300, bbox_inches='tight')
            
            plt.show()
            return selected_points_on_au, selected_points_on_nacl
        elif selection_mode=='all':   
            selected_points_on_nacl_all=[]
            for nacl_label_id in nacl_label_id_list:
                selected_points_on_nacl=self.select_farthest_point_from_terrace(terrace_labels=self.img_global_prop.terrace_labels,  label_id=nacl_label_id, plot_show=True, **img_params['points_nacl'])
                selected_points_on_nacl_all+=selected_points_on_nacl
                plt.savefig(f'{save_folder}/points_on_nacl_{save_name}_{nacl_label_id}.svg', dpi=300, bbox_inches='tight')
                plt.show()
            return selected_points_on_au, selected_points_on_nacl_all






        


        


