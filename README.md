# AutoOSS_nanonis


<!-- Badges -->
[![Paper](https://img.shields.io/badge/Paper-arXiv-blue)](https://doi.org/10.1021/jacs.4c14757)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![GitHub issues](https://img.shields.io/github/issues/USERNAME/REPO)](https://github.com/Meganwu/AutoOSS_nanonis)
[![Documentation Status](https://readthedocs.org/projects/YOURDOC/badge/?version=latest)](https://YOURDOC.readthedocs.io/en/latest/?badge=latest)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.xxxxx.svg)](https://doi.org/10.5281/zenodo.13761822)
[![GitHub Release](https://img.shields.io/github/v/release/USERNAME/REPO)](https://github.com/USERNAME/REPO/releases)

---

<img src="AutoOSS_web/static/images/main_images/AutoOSS logo.png" alt="Logo by manipulating molecules (all autonomously implemented by our software AutoOSS" style="width:90%;">

# 📑 Table of Contents
- [About](#about)
- [Features](#features)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Documentation](#documentation)
- [Releases](#releases)
- [Citation](#citation)
- [License](#license)




# About AutoOSS
<img src="./Image/total_architecture_zn_color_hel_font.png" alt="Workflow" style="width:90%;">

We developed the framework of AutoOSS (Autonomous on-surface synthesis) to automate chemical reactions (break bond, move fragments, form bond and assebmle structures) in scanning tunneling microscopy based on Nanonis V5 (part function based on Createc is also avaialble on GitHub https://github.com/Meganwu/AutoOSS_nanonis). It comprises the remote connection, target dection module, interpetation module (image classifiers to identify reactants and products), decision-making module to optimize manipulation parameters for each function as well as miscellaneous analysis scritps. 


## Project Structure
```
.
|   LICENSE
|   README.md
\---AutoOSS
    |   __init__.py
    +---action_modules
    |   |   diss_module.py
    |   |   move_module.py
    |   |   scan_module.py
    |   +---assem_module    
    +---env_modules     
    +---img_modules     
    +---img_signal_classifier   
    +---model_params 
    +---nanonisTCP       
    +---rl_modules      
    +---task_script  
    +---test_utils  
    +---utils

          
```

# Installation

## Install from package

1. Clone the repository:
   ```sh
   git clone https://github.com/Meganwu/AutoOSS_nanonis.git

2. Navigate to the main directory
   cd AutoOSS_nanonis

3. Install dependenceies
   pip install -r requirements.txt

## Install from 'conda install'

conda install -c your-anaconda-username your-package-name




# Usage

## env_module


It consists of the interface to remote connection to STM/AFM software to monitor STM, target detection.



## rl_module

The reinforcement learning module aims to optimize manipulation parameters.

## img_module

<img src="./Image/resnet18.png" alt="ResNet18 architecture" style="width:90%;">

Neural network models based on ResNet18 can be applied to identify reactants and products, where bayesian optimization technique is used to optimize hyperparameters like learning rate.

## params
The optimized neural network parameters of image classifiers were uploaded to evalute the protrusion in STM images.

## scan_module

It enables long-duration scanning along a predefined path and automatically detects target molecules, then zooms in to scan them in detail.

## dissociate_module

It introduces active learning or reinforcement learning method to look for proper dissociation parameters by multiple modes (constant current, constant height, pulse).

## move_module

It enables to explore proper manipulation parameters ((constant current, constant height, pulse) to move molecules along precise distance and directions by active learning, reinforcement learning and path planing algorithm.


## associate_module

It introduces active learning or reinforcement learning method to look for proper association parameters by multiple modes (constant current, constant height, pulse).


## assemble_module

It combines all functions above and allow more complicated tasks like assembling designed structures.

<img src="AutoOSS_web/static/images/assem_images/Fig1_overview_clean.png" alt="Assem" style="width:90%;">

We assembled circles with different number of molecules from 3 to 12.

## tip_module

It includes metal tip, CO tip, Br tip.
### Vertical pick-up from adsorbed CO

Low-temperature protocol (5 K, Au surface)
    CO dosing: ~5 × 10⁻⁸ mbar for ~1–2 min
    Pick-up setpoint: +0.5 V, 15 pA
    Retract tip: ≥ 0.3 nm
    Voltage ramp: up to +3 V
    Spectroscopy time: ~5 s

Alternative ramp method (Cu(111), Pt(111))

    Setpoint: 1.0 V, 1 nA
    Increase bias in 0.1 V steps
    Transfer occurs at ~2.3–3.3 V

### Vertical manipulation using controlled spectroscopy

Temperature: 5 K
Surface: Cu(111) or Au(111)
CO dose: 5×10⁻⁸ mbar, 1–2 min
Pick-up:
    Setpoint: 0.5 V, 10–20 pA
    Retract: 0.3 nm
    Pulse: 2–3 V for ~5 s

### Gentle contact pick-up 







## task_script
It includes the script to show all dissociation cases with images and signal curves, to submit tasks, and all analyses in the manuscript. 


# License
Distributed under the MIT License. More details are shown in LICENSE.
