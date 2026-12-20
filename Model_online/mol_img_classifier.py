import sys
sys.path.append(r'C:\Users\wun2\github\autooss_nanonis_20261123_finland')

from AutoOSS.img_signal_classifier.img_data_2_class import train_loader, test_loader
from AutoOSS.img_modules.img_net_framework import *
from AutoOSS.img_modules.img_conv import *

from datetime import datetime
import pandas as pd


if __name__ == "__main__":


    method='resnet18'
    model = ResNet18(1, 2)
    lr = 0.0001
    output_dir='output_product_2_%s_%s_%s' % (lr, method, datetime.now().strftime("%Y%m%d-%H%M"))

    net=img_classifier(model, device='cuda', output_dir=output_dir, learning_rate=lr)
    net.model_train(train_loader=train_loader, val_loader=test_loader, episodes=800, device='cuda', tensorboard=True)
