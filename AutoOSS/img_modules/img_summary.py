'''Evaluate one scan from three aspects: tip quality, terraces and molecules.

Notebook:  summary, df_mol = evaluate_file(file_path, plot=True)
Terminal:  python -m AutoOSS.img_modules.img_summary file_path_30nm.txt result_30nm
'''
import sys

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from AutoOSS.img_modules.img_attrib import mol_property
from AutoOSS.img_modules.img_evaluator import img_all_evaluator
from AutoOSS.utils.extract_img_from_sxm import extract_scan_from_sxm

MOL_COLUMNS = ['x_nm', 'y_nm', 'px', 'py', 'terrace', 'fraction']


def find_terrace(labels, ellipse, gap=6, ring=8):
    '''Most common terrace in a ring (pixels) around a molecule, and its share of the ring.'''
    (cx, cy), (w, h), angle = ellipse
    mask = np.zeros(labels.shape, np.uint8)
    for grow, value in [(gap + ring, 1), (gap, 0)]:   # fill outer ellipse, clear inner one
        cv2.ellipse(mask, ((cx, cy), (w + 2*grow, h + 2*grow), angle), value, -1)
    around = labels[(mask == 1) & (labels > 0)]       # label 0 = step edge
    if around.size == 0:
        return 0, 0.0
    counts = np.bincount(around)
    return int(counts.argmax()), round(counts.max() / around.size, 2)


def evaluate_img(img, x=0, y=0, w=30, h=30, angle=0, mol_area_limit=(1, 15), plot=False):
    '''Return (summary dict, table of molecules). Positions and sizes in nm.'''
    # 1. tip and terraces
    quality = img_all_evaluator(img, x, y, w, h, angle, mol_area_limit=mol_area_limit)
    quality.score_img()
    labels = quality.img_global_prop.terrace_labels

    # 2. molecules (mol_property draws on the image and on the current axes)
    fig, ax = plt.subplots(1, 3, figsize=(12, 4))
    mols = mol_property(img.copy(), x, y, w, h, angle)
    mols.center_points_from_contour(mode='large', gradient=True, mol_area_limit=mol_area_limit)

    # 3. combine: terrace of each molecule
    df_mol = pd.DataFrame(
        [[*center, *ellipse[0], *find_terrace(labels, ellipse)]
         for center, ellipse in zip(mols.detect_mols_center_from_contours, mols.detect_mols_from_contours)],
        columns=MOL_COLUMNS)

    summary = {
        'tip_condition': quality.tip_condition,
        'streak_amplitude': quality.streak_amplitude,
        'terrace_count': quality.terrace_count,
        'terrace_roughness': quality.terrace_roughness,
        'mol_count': len(df_mol),
        'mols_per_terrace': df_mol['terrace'].value_counts().sort_index().to_dict(),
    }

    if plot:
        ax[0].imshow(img, cmap='gray')
        ax[0].set_title(f"tip: {quality.tip_condition}")
        ax[1].imshow(labels, cmap='nipy_spectral')
        ax[1].set_title(f"terraces: {quality.terrace_count}")
        ax[2].set_title(f"molecules: {len(df_mol)}")
        for m in df_mol.itertuples():
            ax[1].text(m.px, m.py, f"T{m.terrace}", color='white', ha='center', va='center')
        plt.show()
    plt.close(fig)
    return summary, df_mol


def evaluate_file(file_path, **kwargs):
    '''Evaluate one .sxm file.'''
    img, x, y, w, h, angle = extract_scan_from_sxm(file_path, params_show=True, gray_scale=False)   # raw heights in m, positions in nm
    return evaluate_img(img, x, y, w, h, angle, **kwargs)


def evaluate_list(list_file, out_name):
    '''Evaluate every path in list_file; save <out_name>_img.csv and <out_name>_mol.csv.'''
    with open(list_file, encoding='utf-8') as f:
        paths = [line.strip() for line in f if line.strip()]
    summaries, tables = [], []
    for path in paths:
        try:
            summary, df_mol = evaluate_file(path)
        except Exception as e:                        # keep going, but record the failure
            summary, df_mol = {'error': repr(e)}, pd.DataFrame(columns=MOL_COLUMNS)
            plt.close('all')
        summaries.append({'file_path': path, **summary})
        tables.append(df_mol.assign(file_path=path))
    pd.DataFrame(summaries).to_csv(f'{out_name}_img.csv', index=False)
    if tables:
        pd.concat(tables).to_csv(f'{out_name}_mol.csv', index=False)


if __name__ == '__main__':
    evaluate_list(sys.argv[1], sys.argv[2])
