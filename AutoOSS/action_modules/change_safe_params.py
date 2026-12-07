import time

def change_calibration(nano_control, channel=None, mode='move', change_gain_height=0.8, change_gain_current=None):
    """
    Change the calibration parameter safely when the current needs to be above 10^9 (channel 13, default params for scanning).

    Parameters:
    - nano_control: The nano control object to interact with the hardware.
    - channel (int): The channel number for which the calibration is to be changed (default is 13 for scanning and 11 for manipulation).
    - mode (str): The mode of operation, either 'scan' or 'move' (default is 'move').
    - change_gain_height (float): The height change to apply (in nm).
    - change_gain_current (float): The current setpoint to apply (in nA). If None, defaults are used based on mode.

    Returns:
    None
    """
# Back to manipulate Gain

    nano_control.ZController.OnOffSet(False)
    time.sleep(2)
    start_z=nano_control.ZController.ZPosGet() 

    if change_gain_current is None:
        if mode=='move':
            change_gain_current=0.03  # nA
        elif mode=='scan':
            change_gain_current=0.01  # nA
    z_value=start_z+change_gain_height*1e-9
    nano_control.ZController.ZPosSet(z_value)


    if channel is None:
        if mode=='move':
            channel=11
        elif mode=='scan':
            channel=13

    nano_control.Current.GainSet(channel)
    nano_control.ZController.SetpntSet(change_gain_current*1e-9)

    nano_control.ZController.OnOffSet(True)

