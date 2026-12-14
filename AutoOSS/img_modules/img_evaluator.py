from .img_global_prop import *
from .img_attrib import *

THRESHOLD = {'streak_amplitude': 0.011,
             }


class img_all_evaluator:
    def __init__(self, img, scan_center_x=0, scan_center_y=0, scan_size_w=None, scan_size_h=None, scan_angle=0, mol_area_limit=[2, 6]):
        self.img = img
        self.scan_center_x = scan_center_x
        self.scan_center_y = scan_center_y
        self.scan_size_w = scan_size_w
        self.scan_size_h = scan_size_h
        self.scan_angle = scan_angle
        self.mol_area_limit = mol_area_limit


    def score_img(self):
        self.evaluate_img_global_prop()
        # self.evaluate_img_mol_prop()
        if self.streak_amplitude > THRESHOLD['streak_amplitude']:
            self.tip_condition = 'bad'
        else:
            self.tip_condition = 'good'

    def evaluate_img_global_prop(self):
        self.img_global_prop = img_global_property(self.img, scan_center_x=self.scan_center_x, scan_center_y=self.scan_center_y, scan_size_w=self.scan_size_w, scan_size_h=self.scan_size_h, scan_angle=self.scan_angle)
        metrics = self.img_global_prop.analyze()

        for metric, value in metrics.items():
            setattr(self, metric, value)



    def evaluate_img_mol_prop(self):
        if self.scan_size_w is not None and self.scan_size_h is not None :
            self.scan_size_w=self.img.shape[1]
            self.scan_size_h=self.img.shape[0]
        self.img_mol_prop=mol_property(self.img, scan_center_x= self.scan_center_x, scan_center_y=self.scan_center_y, scan_size_w=self.scan_size_w, scan_size_h=self.scan_size_h, scan_angle=self.scan_angle)
        # img_prop.detect_contours()
        self.img_mol_prop.center_points_from_contour(mol_area_limit=self.mol_area_limit, mol_circularity_limit=[0.001, 1.6], mode='large', gradient=False)

        


