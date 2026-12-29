import sys
import numpy as np
import pandas as pd
import time
from collections import namedtuple
import os
os.environ['KMP_DUPLICATE_LIB_OK']='True'
from matplotlib import pyplot as plt, patches


import sys
sys.path.append(rf"C:\Users\wun2\github\autooss_nanonis_20261123_finland")



from AutoOSS.rl_modules_tipform.sac_agent import *

from AutoOSS.rl_modules_tipform.sac_agent import sac_agent
from AutoOSS.env_modules.episode_memory import Episode_Memory
from AutoOSS.rl_modules_tipform.replay_memory import HerReplayMemory



from scipy.spatial import distance


import sys
import numpy as np
import pandas as pd
import time
from collections import namedtuple
import os
os.environ['KMP_DUPLICATE_LIB_OK']='True'
from matplotlib import pyplot as plt, patches


from AutoOSS.nanonisTCP.nanonisController import nanonisController
from AutoOSS.action_modules.scan_module import ScanModule
from AutoOSS.action_modules.diss_module import DissModule
from AutoOSS.action_modules.move_module import MoveModule
from AutoOSS.action_modules.action_utils import *
from AutoOSS.action_modules.update_region import *
from test_param import *
from AutoOSS.action_modules.form_evaluate_tip import *
from AutoOSS.action_modules.form_tip_module import *
from AutoOSS.action_modules.property_measure_module import *


from tqdm import tqdm
from AutoOSS.img_modules.img_evaluator import *
from AutoOSS.utils.extract_img_from_sxm import *

nano_control=nanonisController()  # Initialize the nanonis controller instance

scan_action=ScanModule(nano_control)
diss_action=DissModule(nano_control)
move_action=MoveModule(nano_control)
formtip_action=TipModule(nano_control)



scan_params_large={"Scan_speed": 70,                      # Scan speed in nm/s
                #    "Scan_center_x": 0,                   # Center x position in nm
                #    "Scan_center_y":  0,                   # Center y position in nm  
        "Scan_size_w":30,                       # Scan image size in nm
        "Scan_size_h": 30,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias":-1.0,                      # Sample bias in V
        "Scan_current": 0.005,                    # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        "Scan_proportional_gain": 0.003,        # Scan P gain proportional nm
        "Scan_time_constant": None,        # Scan time constant in s
        "Scan_save_name": "before_"
}


scan_params_small={"Scan_speed": 20,                      # Scan speed in nm/s
                #    "Scan_center_x": 0,                   # Center x position in nm
                #    "Scan_center_y":  0,                   # Center y position in nm  
        "Scan_size_w": 5,                       # Scan image size in nm
        "Scan_size_h": 5,                       # Scan image size in nm
        "Scan_angle": 0,                        # Scan angle in degrees        "Scan_size_w": 20,                       # Scan image size in nm
        "Scan_bias":-1.0,                      # Sample bias in V
        "Scan_current": 0.005,                    # Tunneling current in nA
        "Scan_pixels":256,                      # Scan size in nm
        "Scan_proportional_gain": 0.003,        # Scan P gain proportional nm
        "Scan_time_constant": None,        # Scan time constant in s
        "Scan_save_name": "before_"
}




from AutoOSS.img_modules.img_evaluator import img_all_evaluator
from AutoOSS.utils.extract_img_from_sxm import numpy_f4_to_grayscale


class TipformToy:
    def __init__(self):
        # Define the fixed points
        self.done = False
        self.step_count = 0
    def reset(self, scan_action):
        scan_action.perform_single_scan()
        img=scan_action.get_scan_img()
        self.init_state=numpy_f4_to_grayscale(img)

        img_quality_score=img_all_evaluator(self.init_state) # , scan_center_x= scan_center_x, scan_center_y=scan_center_y, scan_size_w=scan_size_w, scan_size_h=scan_size_h, scan_angle=scan_angle)
        img_quality_score.score_img()

        

        if img_quality_score.tip_condition=='good':
            self.done=True
        else:
            self.done=False

        self.step_count = 0
        self.state = self.init_state
        info={'state':self.state, 'state_tip_condition': img_quality_score.tip_condition}
        self.img_info = info
        return self.state, self.done, info
    def step(self, action, nano_control, scan_action, form_tip_region):
        # Action is a vector that moves the agent
        print('action:', action)

        tip_height = action[0]
        tip_bias = action[1]

        formtip_action.tip_form_action_shaper(tip_height=tip_height, tip_bias=tip_bias,tip_form_region_candidates=form_tip_region)
        nano_control.FolMe.XYPosSet(scan_action.Scan_center_x*1e-9, scan_action.Scan_center_y*1e-9, Wait_end_of_move=True)
        scan_action.perform_single_scan()
        img=scan_action.get_scan_img()
        self.next_state=numpy_f4_to_grayscale(img) 

        img_quality_score=img_all_evaluator(self.next_state) # , scan_center_x= scan_center_x, scan_center_y=scan_center_y, scan_size_w=scan_size_w, scan_size_h=scan_size_h, scan_angle=scan_angle)
        img_quality_score.score_img()

        self.step_count += 1
   
        if img_quality_score.tip_condition=='good':
            reward=1
            self.done=True
            self.step_count = 0
        else:
            reward=0
            self.done=False
            if self.step_count >= 5:
                self.done=True
                self.step_count = 0


 

        self.state = self.next_state

        info={'tip_height': tip_height, 'tip_bias': tip_bias, 'reward': reward, 'next_state': self.next_state, 'next_state_tip_condition': img_quality_score.tip_condition}
        return self.next_state, reward, self.done, info
    def render(self):
        print(f"tip forming done: {self.done}")



    next_region_generator = GridScan(bound=(-200, 200, -200, 200), scan_size_w=30, scan_size_h=30)
    next_region_generator.reset()
    os.makedirs(rf'./scan_results', exist_ok=True)
    import datetime

    from AutoOSS.utils.extract_img_from_sxm import numpy_f4_to_grayscale
    Y,m,d,H,M,S=map(int,datetime.datetime.now().strftime('%Y %m %d %H %M %S').split())
    save_date=rf'{Y}{m}{d}{H}{M}'
    save_folder=rf'./scan_results/{save_date}'
    os.makedirs(save_folder, exist_ok=True)
    form_tip_region=np.array([[-300, 300-i*50] for i in range(10)] + [[300-i*50, 300] for i in range(10)])

    region_id=0
    episode_start=0
    num_episodes=10
    tipform_env = TipformToy()



    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    replay_size=1000000 #Set memory size

    memory = HerReplayMemory(replay_size, tipform_env, strategy = 'future')
    episode_memory = Episode_Memory()



    c_k_min = 500
    eta = 0.994
    max_ep_len = 5
    torch.device("cuda" if torch.cuda.is_available() else "cpu")


    lr= 0.0001  # default 0.0003
    gamma = 0.9     # default 0.9
    tau = 0.005       # default 0.005
    batch_size= 128 # Set minibatch size default 64
    

    
    #Set the action space range
    ACTION_SPACE = namedtuple('ACTION_SPACE', ['high', 'low'])
    # action_space = ACTION_SPACE(high = torch.tensor([1, 1, 1, 1]), low = torch.tensor([-1, -1, 0.25, 0.0]))  # 4 D
    
    action_space = ACTION_SPACE(high = torch.tensor([1, 1]), low = torch.tensor([0, 0]))

    
    #Initialize the soft actor-critic agent
    alpha = 1.0
    add_step_i=True
    agent = sac_agent(num_inputs = 128, num_actions = 2, action_space = action_space, device=device, hidden_size=256, lr=lr, gamma=gamma, tau=tau, alpha=alpha)


    with open(rf'{save_folder}/sac_tipform_log.txt', 'a') as f:
        f.write('i_episode, region_id, step, tip_height, tip_bias, reward, state_tip_condition, next_state_tip_condition\n')


    for i_episode in range(episode_start,episode_start+num_episodes):

        print('Episode:', i_episode)
        episode_reward, episode_steps = 0, 0
        done = True
        while done:
            scan_ref_region_x, scan_ref_region_y=next_region_generator.next_region()
            region_name=rf'au_nacl_{save_date}_R{region_id}'
            scan_region_params_update(scan_action, scan_params=scan_params_large, scan_center=[scan_ref_region_x, scan_ref_region_y])
            nano_control.Scan.PropsSet(series_name=region_name)
            state, done, info = tipform_env.reset(scan_action=scan_action)
            print('i_episode:', i_episode, 'region_id:', region_id, 'done:', done)
            

            with open(rf'{save_folder}/info_{region_name}.pkl', 'wb') as f:
                pickle.dump(info, f)

            region_id += 1

        episode_memory.update_memory_reset(tipform_env.img_info, i_episode, info)
        step=0
        while not done:
            action = agent.select_action(state)
            print('i_episode:', i_episode, 'region_id:', region_id, 'action:', action)
            #    action = np.clip(np.random.normal(action, var), 0, 1) 
            

            next_state, reward, done, info = tipform_env.step(action, nano_control, scan_action, form_tip_region)

            with open(rf'{save_folder}/sac_tipform_log.txt', 'a') as f:
                f.write('{}, {}, {}, {}, {}, {}, {}, {}\n'.format(i_episode, region_id, step, tipform_env.tip_height, tipform_env.tip_bias, reward, info['state_tip_condition'], info['next_state_tip_condition']))

            print('step:', tipform_env.step_count, 'reward:', reward)

            # with open(rf'{save_folder}/sac_tipform_action.txt', 'a') as f:
            #     f.write('i_episode: {}, state_1: {}, state_2: {}, state_1_next: {}, state_2_next: {}, x1: {}, x2: {}, reward: {}\n'.format(i_episode, state[0], state[1], next_state[0], next_state[1], action[0], action[1], reward))
            #     #f.write('{}, {}, {}, {}, {}\n'.format(i_episode, step, action[0], action[1], env_toy.dist))


            # step+=1
            # episode_steps+=1
            episode_reward+=reward
            mask = float(not done)
            memory.push(state,action,reward,next_state,mask)
            episode_memory.update_memory_step(state, action, next_state, reward, done, info)

            


            if (len(memory)>batch_size) and done_num>1:
                agent.update_parameters(memory, batch_size, c_k)

            if done:
                done_num=done_num+1

            state = next_state

            if done:
                break

        with open(rf'{save_folder}/sac_tipform_reward.txt', 'a') as f:
            f.write('{}, {}, {}\n'.format(i_episode, episode_reward, episode_steps))

        print('Episode:', i_episode, 'Reward:', episode_reward, 'Steps:', episode_steps)

        if i_episode % 1000 == 0:
            torch.save(agent.critic.state_dict(), '%s/sac_tipform_critic_best.pth' % save_folder)