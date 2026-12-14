import numpy as np
import pandas as pd
import time
from collections import namedtuple
import os
os.environ['KMP_DUPLICATE_LIB_OK']='True'
from matplotlib import pyplot as plt, patches



from AutoOSS.rl_modules.sac_agent import *

from AutoOSS.rl_modules.sac_agent import sac_agent
from AutoOSS.env_modules.episode_memory import Episode_Memory
from AutoOSS.rl_modules.replay_memory import HerReplayMemory



from scipy.spatial import distance
from scipy.stats import norm

np.random.seed(2)  # reproducible


class env_toy:
    def __init__(self):
        self.state = np.array([0, 0])

    def reset(self):
        self.atom_pos=np.array([0, 0])
        self.state=self.atom_pos
        self.length=0.3
        self.thresh=0.1
        self.goal=np.array([1, 1])
        self.dist_start=distance.euclidean(self.atom_pos, self.goal)
        info={'state':self.state}
        self.img_info = info
        return self.state, info
    
    def step(self, action):
        
        self.next_state = self.atom_pos+action*self.length
        

        reward, dist=self.compute_reward(self.next_state)
        
        if dist<self.thresh:
            done_move=True
        else:
            done_move=False
        

        info={'state':self.state, 'action': action, 'reward': reward, 'next_state': self.next_state}
        self.atom_pos=self.next_state
        return self.next_state, reward, done_move, info

    def compute_reward(self, pos):
        
        dist=distance.euclidean(pos, self.goal)
        if dist<self.thresh:
            reward=1
        
        else:
            reward= -dist+self.dist_start
            
    
            
        self.dist_start=dist
     
        return reward, dist





file_path ='sac_test_succ_expert_0.0001_0.9_0.005/sac_reward.txt'
reward=pd.read_csv(file_path, sep=',|:', header=None)


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
env_toy = env_toy()
#TODO
replay_size=1000000 #Set memory size

memory = HerReplayMemory(replay_size, env_toy, strategy = 'future')
episode_memory = Episode_Memory()
#TODO
#Set the folder name to store training data and neural network weight
# folder_name =  'C:/LocalUserData/User-data/phys-asp-lab/nian_auto_spm/test_nian_ddpg_new_1208'
# if not os.path.exists(folder_name):
#     os.makedirs(folder_name)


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
 
action_space = ACTION_SPACE(high = torch.tensor([1, 1]), low = torch.tensor([-1, -1]))

 
#Initialize the soft actor-critic agent
alpha = 1.0
add_step_i=True
 
  
agent = sac_agent(num_inputs = 2, num_actions = 2, action_space = action_space, device=device, hidden_size=256, lr=lr, gamma=gamma, tau=tau, alpha=alpha)

# Load the trained model weights

folder_name =  'move_sac_100_continue_0.0001_0.9_0.005'

agent.critic.load_state_dict(torch.load('%s/sac_critic_best.pth' % folder_name))
agent.critic_target.load_state_dict(torch.load('%s/sac_critic_best.pth' % folder_name))
agent.policy.load_state_dict(torch.load('%s/sac_policy_best.pth' % folder_name))
agent.alpha=torch.load('%s/sac_alpha_best.pth' % folder_name)


# Test the trained model

episode_start=0
num_episodes=10000
max_steps=100
batch_size=128
c_k = 500
done_num=0

torch.manual_seed(19)
eps=0.05
var=0.01

for i_episode in range(100):
    print('Episode:', i_episode)
    episode_reward, episode_steps = 0, 0
    done_move = False
    state, info = env_toy.reset()
    env_toy.atom_pos=np.array([2, 0])
    state = env_toy.atom_pos
    step=0
    plt.scatter(env_toy.atom_pos[0], env_toy.atom_pos[1], color='blue',s=100)
    plt.scatter(env_toy.goal[0], env_toy.goal[1], color='green',s=100)
    while not done_move:
        if step>max_steps:
            break
        action = agent.select_action(state,eval=True)
        next_state, reward, done_move, info = env_toy.step(action)
        
        step+=1
        episode_steps+=1
        episode_reward+=reward

        print('i_episode:', i_episode, 'step:', step, 'state:', state, 'action:', action, 'reward:', reward, 'done:', done_move)
        plt.scatter(env_toy.atom_pos[0], env_toy.atom_pos[1], color='red')

        # with open('%s/sac_test.txt' % folder_name, 'a') as f:
        #     f.write('i_episode: {}, step: {}, state: {}, action: {}, reward: {}, done: {}\n'.format(i_episode, step, state, action, reward, done_move))
        # with open('%s/sac_action.txt' % folder_name, 'a') as f:
        #     f.write('i_episode: {}, state_1: {}, state_2: {}, state_1_next: {}, state_2_next: {}, x1: {}, x2: {}\n'.format(i_episode, state[0], state[1], next_state[0], next_state[1], action[0], action[1]))

        if done_move:
            break

        state = next_state         
        
        if done_move:
            break


# Save model weights after training


torch.save(agent.critic.state_dict(), '%s/sac_critic_best.pth' % folder_name)
torch.save(agent.critic_target.state_dict(), '%s/sac_critic_target_best.pth' % folder_name)
torch.save(agent.policy.state_dict(), '%s/sac_policy_best.pth' % folder_name)
torch.save(agent.alpha, '%s/sac_alpha_best.pth' % folder_name)