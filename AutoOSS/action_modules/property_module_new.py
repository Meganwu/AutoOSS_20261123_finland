'''Test one tip action: image before -> action -> image after, saved as one figure.'''
import os

import matplotlib.pyplot as plt

from AutoOSS.action_modules.action_utils import scan_region_params_update


class PointPropModule:
    def __init__(self, nano_control, save_folder=None):
        self.nano_control = nano_control
        self.save_folder = save_folder or os.getcwd()

    def _show_scan(self, scan_action, ax, ref_point, save_name=None):
        '''Plot the current scan image with the reference point; save its data if save_name is given.'''
        plt.sca(ax)
        if save_name:
            scan_action.save_scan_info(save_name=os.path.join(self.save_folder, f'{save_name}.pkl'))
        scan_action.get_scan_img()
        ax.scatter(*ref_point, color='red', marker='x', s=200)

    def _run_test(self, action, scan_action, ref_point, name, label, title='', scan_params=None, save_each_action=False):
        '''Shared steps of all tests. `action` is a function without arguments.'''
        fig, axes = plt.subplots(1, 3, figsize=(8, 3))
        before, after = (f'{name}_{when}_{label}' if save_each_action else None for when in ('before', 'after'))

        # keep the current scan frame
        scan_region_params_update(scan_action, scan_params=scan_params, keep=True)
        scan_action.Scan_c_height_ref_pos = ref_point
        self._show_scan(scan_action, axes[0], ref_point, before)

        plt.sca(axes[1])                  # signals plotted by the action go here
        action()

        # the action may have changed the scan parameters, so set them again
        scan_region_params_update(scan_action, scan_params=scan_params, keep=True)
        scan_action.perform_single_scan()
        self._show_scan(scan_action, axes[2], ref_point, after)

        axes[2].set_title(title)
        fig.savefig(os.path.join(self.save_folder, f'{name}_{label}.png'), dpi=300)
        plt.show()

    # **kwargs of each test: scan_params, save_each_action

    def test_pulse(self, scan_action, formtip_action, ref_point, pulse_bias=1.0, pulse_height=0.1, pulse_width=0.2, save_id='test', **kwargs):
        '''Bias pulse at ref_point (nm). Units: V, nm, s.'''
        self._run_test(
            lambda: formtip_action.perform_single_pulse(scan_action, ref_point=ref_point, pulse_height=pulse_height,
                                                        pulse_bias=pulse_bias, pulse_width=pulse_width),
            scan_action, ref_point, 'pulse', f'{save_id}_{pulse_bias}_{pulse_height}_{pulse_width}',
            title=f'{pulse_bias} V, {pulse_height} nm, {pulse_width} s', **kwargs)

    def test_diss(self, scan_action, diss_action, ref_point, save_id='test', **kwargs):
        '''Dissociation with the position and parameters already set in diss_action.'''
        self._run_test(diss_action.perform_single_diss, scan_action, ref_point, 'diss', save_id, **kwargs)

    def test_move(self, scan_action, move_action, ref_point, main_nanonis_directory, save_id='test', move_params=None, **kwargs):
        '''Height search with the positions already set in move_action.
        move_params: changes to the defaults of perform_move_params_height_search.'''
        params = dict(plot_signal=True, plot_show=False, save_folder=self.save_folder,
                      main_nanonis_directory=main_nanonis_directory, **(move_params or {}))
        self._run_test(lambda: move_action.perform_move_params_height_search(**params),
                       scan_action, ref_point, 'move', save_id, **kwargs)

    def test_scan_params(self, scan_action, ref_point, save_id='test', scan_params=None, **kwargs):
        '''Bias sweep with the positions and parameters already set in bias_action.
        scan_params: changes to the defaults of perform_single_scan.'''
        params = dict(plot_signal=True, plot_show=False, save_folder=self.save_folder,
                      **(scan_params or {}))
        self._run_test(lambda: scan_action.perform_single_scan(**params),
                       scan_action, ref_point, 'bias', save_id, **kwargs)
