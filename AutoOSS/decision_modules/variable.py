




class Variable:
    def __init__(self, variable):
        '''
        :param variable: dictionary of variable names and their corresponding ranges or options
        '''
        self.variable = variable
        pass

    def scan_param_convert(self, nano_control, scan_action):
        """
        Generate all possible combinations of candidates using grid search.
        """
        if not self.variable:
            raise ValueError("No candidates provided for decision making.")
        scan_params_search={item[0]: item[1] for item in self.variable.items() if hasattr(scan_action, item[0])}
        # scan_region_params_update(nano_control, scan_action, scan_params_default=self.variable, scan_center=None, scan_size=None, keep=False)
        return scan_params_search

    def move_param_convert(self, nano_control, move_action):
        """
        Generate all possible combinations of candidates using grid search.
        """
        if not self.variable:
            raise ValueError("No candidates provided for decision making.")
        move_params_search={item[0]: item[1] for item in self.variable.items() if hasattr(move_action, item[0])}
        # move_region_params_update(nano_control, move_action, move_params_default=self.variable, move_center=None, move_size=None, keep=False)
        return move_params_search


    def diss_param_convert(self, nano_control, diss_action):
        """
        Generate all possible combinations of candidates using grid search.
        """
        if not self.variable:
            raise ValueError("No candidates provided for decision making.")
        diss_params_search={item[0]: item[1] for item in self.variable.items() if hasattr(diss_action, item[0])}
        # diss_region_params_update(nano_control, diss_action, diss_params_default=self.variable, diss_center=None, diss_size=None, keep=False)
        return diss_params_search

    def formtip_param_convert(self, nano_control, formtip_action):
        """
        Generate all possible combinations of candidates using grid search.
        """
        if not self.variable:
            raise ValueError("No candidates provided for decision making.")
        formtip_params_search={item[0]: item[1] for item in self.variable.items() if hasattr(formtip_action, item[0])}
        #formtip_region_params_update(nano_control, formtip_action, formtip_params_default=self.variable, formtip_center=None, formtip_size=None, keep=False)
        return formtip_params_search