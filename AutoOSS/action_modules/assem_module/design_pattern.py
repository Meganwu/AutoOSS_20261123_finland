
# -*- coding: utf-8 -*-
"""
Example of design patterns for AutoOSS action modules.
Created on Thu Dec 23 2025
Author: Nian Wu
Email: nian.wu@aalto.fi
"""
import numpy as np
import matplotlib.pyplot as plt



def convert_design_to_scan_coords(design_mols_nm, x_nm=None, y_nm=None, w_nm=None, h_nm=None):
    """
    Convert design molecule positions from design coordinates to scan coordinates.
    
    Parameters:
    design_mols_nm (array-like): Array of design molecule positions [[x1, y1], [x2, y2], ...] in nm.
    ref_point_nm (array-like): Reference point in scan coordinates [x_ref, y_ref] in nm.
    ref_dist_nm (array-like): Reference distance vector in design coordinates [dx_ref, dy_ref] in nm.
    ref_angle_deg (float): Angle between design and scan coordinates in degrees.
    
    Returns:
    np.ndarray: Converted molecule positions in scan coordinates.
    """

    lowest_y=min(design_mols_nm[:,1])

    mean_x=np.mean(design_mols_nm[:,0])


    design_mols_nm[:,0]=design_mols_nm[:,0]+x_nm-mean_x
    design_mols_nm[:,1]=design_mols_nm[:,1]+y_nm-lowest_y-h_nm/2+5

    plt.scatter(design_mols_nm[:,0], design_mols_nm[:,1], s=100, c='red')

# Line pattern

def line_pattern(mol_num=5, mol_dist=4, method='horizontal'):
    """
    Generate a grid pattern of molecules.
    
    Parameters:
    mol_num (int): Number of molecules in the line.
    mol_dist (float): Distance between molecules in nm.
    method (str): 'horizontal' or 'vertical' line.
    Returns:
    np.ndarray: Converted molecule positions in scan coordinates.
    """


    design_mols_nm=[]

    for i in range(mol_num):
            
            if method=='horizontal':

                design_mols_nm.append([i*mol_dist, 0])
            else:
                design_mols_nm.append([0, i*mol_dist])
        

        
    design_mols_nm=np.array(design_mols_nm)  # nm
    return design_mols_nm




# Grid pattern

def grid_pattern(row_num=5, col_num=5, mol_col_dist=4, mol_row_dist=4):
    """
    Generate a grid pattern of molecules.
    
    Parameters:
    row_num (int): Number of rows in the grid.
    col_num (int): Number of columns in the grid.
    mol_col_dist (float): Distance between columns in nm.
    mol_row_dist (float): Distance between rows in nm.
    Returns:
    np.ndarray: Converted molecule positions in scan coordinates.
    """


    design_mols_nm=[]

    for i in range(row_num):

        for j in range(col_num):
            design_mols_nm.append([i*mol_col_dist, j*mol_row_dist])
        

        
    design_mols_nm=np.array(design_mols_nm)  # nm
    return design_mols_nm


# circle pattern

def circle_pattern(circle_radius=10, circle_length=12, center=[0, 0], w_factor=1, h_factor=1):
    """
    Generate a 'circle' or 'ellipse' pattern of molecules.
    
    Parameters:
    circle_radius (float): Radius of the circle in nm.
    circle_length (int): Number of molecules in the circle.
    center (list): Center of the circle [x_center, y_center] in nm.

    
    Returns:
    np.ndarray: Converted molecule positions in scan coordinates.
    """


    theta = np.linspace(0, 2*np.pi, circle_length, endpoint=False)

    if w_factor==h_factor:
        print('Generating circle pattern...')
    else:
        print('Generating ellipse pattern...')


    design_mols_nm=[]

    for angle in theta:
        x = circle_radius * w_factor * np.cos(angle)
        y = circle_radius * h_factor * np.sin(angle)
        design_mols_nm.append([x + center[0], y + center[1]])
        
    
        
    design_mols_nm=np.array(design_mols_nm)  # nm
    return design_mols_nm











# AutoOSS logo

design_mols_nm=[]

design_mols_nm_A=[]
mol_dist=3
interval=2

x1=np.array([ -i for i in range(0, 11, interval)])

x3=np.array([ i for i in range(2, 11, interval)])

x4=np.array([ i for i in range(-interval*1, interval*3, 2*interval)])

y1=x1*mol_dist
#y2=(x2-6)*mol_dist
y3=x3*-mol_dist
#y4=(x4+6)*-mol_dist
y4=np.array([-mol_dist*3*interval for _ in x4])

design_mols_nm_A=design_mols_nm_A+list(np.column_stack((x1, y1)))  
design_mols_nm_A=design_mols_nm_A+list(np.column_stack((x3, y3)))
design_mols_nm_A=design_mols_nm_A+list(np.column_stack((x4, y4)))

lowest_y=min([y for x, y in design_mols_nm_A])


design_mols_nm_A=[[x, y - lowest_y] for x, y in design_mols_nm_A]


design_mols_nm_u=[]

mol_dist=6 # np

chain_length=4 # number of monomers in a chain

vert_length=4

center=[40, 0]  # nm


for i in range(chain_length):
    design_mols_nm_u.append([i*mol_dist, 0])
    
    
for j in range(1, vert_length):
    design_mols_nm_u.append([ (chain_length-2)*mol_dist , j*mol_dist])
    design_mols_nm_u.append([ (chain_length-4)*mol_dist , j*mol_dist])
    
    
#design_mols_nm_u.append([ -0.5*mol_dist , 0.1*mol_dist])

#design_mols_nm_u.append([ (chain_length-0.2)*mol_dist ,(-vert_length+1+0.2)*mol_dist])

design_mols_nm_u[0]=[(0.2)*mol_dist, 0.4*mol_dist]
design_mols_nm_u[2]=[2*mol_dist, 0.4*mol_dist]
design_mols_nm_u[3]=[(4-1.5)*mol_dist, 0]
design_mols_nm_u[8]=[(0.2)*mol_dist, (vert_length-1)*mol_dist]
design_mols_nm_u[9]=[(chain_length-2+0.2)*mol_dist, (vert_length-1)*mol_dist]

lowest_y=min([y for x, y in design_mols_nm_A])


design_mols_nm_u=[[x+center[0], y - lowest_y+center[1]] for x, y in design_mols_nm_u]





design_mols_nm_t=[]



center=[80, 0]  # nm

mol_dist=5 # np

chain_length=5 # number of monomers in a chain

vert_length=6



for i in range(1, chain_length-1):

        design_mols_nm_t.append([i*mol_dist,  -3*mol_dist])
    
    
for i in range(2, chain_length):
    design_mols_nm_t.append([i*mol_dist,  -6*mol_dist])
    
    
for j in range(1, vert_length):
    design_mols_nm_t.append([ (chain_length-3)*mol_dist , -j*mol_dist])
    
    
design_mols_nm_t[4]=[(chain_length-2)*mol_dist, -(vert_length+0.16)*mol_dist]

design_mols_nm_t[5]=[(chain_length-1)*mol_dist, -(vert_length-0.20)*mol_dist]


del design_mols_nm_t[1]
    
design_mols_nm_t=np.array(design_mols_nm_t)  # nm

lowest_y=min([y for x, y in design_mols_nm_t])


design_mols_nm_t=[[x+center[0], y - lowest_y+center[1]] for x, y in design_mols_nm_t]


circle_radius=8  # nm

circle_length=10

theta = np.linspace(0, 2*np.pi, circle_length, endpoint=False)


center=[140, 0]  # nm


design_mols_nm_o=[]

for angle in theta:
    x = circle_radius * np.cos(angle)
    y = 1.3*circle_radius * np.sin(angle)
    design_mols_nm_o.append([x, y])
    
    

lowest_y=min([y for x, y in design_mols_nm_o])


design_mols_nm_o=[[x+center[0], y - lowest_y+center[1]] for x, y in design_mols_nm_o] 


circle_radius=10 # nm

circle_length=12

theta = np.linspace(0, 2*np.pi, circle_length, endpoint=False)


center=[200, 0]  # nm


design_mols_nm_O=[]

for angle in theta:
    x = circle_radius * np.cos(angle)
    y = 1.5*circle_radius * np.sin(angle)
    design_mols_nm_O.append([x, y])
    
    

lowest_y=min([y for x, y in design_mols_nm_O])


design_mols_nm_O=[[x+center[0], y - lowest_y+center[1]] for x, y in design_mols_nm_O] 



# S
circle_radius=10 # nm

circle_length=6

theta = np.linspace(np.pi/2+np.pi/8, np.pi+np.pi/2-np.pi/8, circle_length)


center=[270, 0]  # nm


design_mols_nm_S=[]

for angle in theta:
    x = circle_radius * np.cos(angle)
    y = circle_radius * np.sin(angle)
    design_mols_nm_S.append([x, y])
 
    
    
for angle in theta[2:]:
    x = circle_radius * np.cos(angle+np.pi)-circle_radius*1.2
    y = -circle_radius*1.55 + circle_radius * np.sin(angle)
    design_mols_nm_S.append([x, y])
 
    

lowest_y=min([y for x, y in design_mols_nm_S])


design_mols_nm_S=[[x+center[0], y - lowest_y+center[1]] for x, y in design_mols_nm_S] 



design_mols_nm_S_2=[[x+50, y] for x, y in design_mols_nm_S] 
    


design_mols_nm=design_mols_nm_A+design_mols_nm_u+design_mols_nm_t+design_mols_nm_o+design_mols_nm_O+design_mols_nm_S+design_mols_nm_S_2

design_mols_nm=np.array(design_mols_nm)  # nm

plt.scatter(design_mols_nm[:,0], design_mols_nm[:,1], s=100, c='red')

plt.xlim(-40, 340)
plt.ylim(-40, 340)

print(len(design_mols_nm_A), len(design_mols_nm_u), len(design_mols_nm_t), len(design_mols_nm_o), len(design_mols_nm_O), len(design_mols_nm_S), len(design_mols_nm_S_2))

