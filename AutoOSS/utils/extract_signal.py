import pandas as pd


def plot_move_signal(file_path= rf"\\LT-AFM7\Data\260115\Au_diss00001.dat"):
    with open(file_path, "r") as f:
        for i, line in enumerate(f):
            if line.strip() == "[DATA]":
                data_start = i + 1
                break

    # print("Data starts at line:", data_start)


    data = pd.read_csv(
        file_path,
        skiprows=data_start,
        sep="\t",
    )
    return data


# use example
# plt.plot([i for i in range(len(data))], data['Current (A)'])