#!/usr/bin/env python
# -*- coding: utf8 -*-
#
"""
Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
nh3 = {
 '1_1': {'freq': 23694.4995, 'gup': 6,  'egy_low':  15.3796, 'J':1, 'A':0.0000001677},
 '2_2': {'freq': 23722.6333, 'gup': 10, 'egy_low':  44.0026, 'J':2, 'A':0.00000022436},
 '3_3': {'freq': 23870.1292, 'gup': 28, 'egy_low':  85.0682, 'J':3, 'A':0.00000025693},
 '4_4': {'freq': 24139.4163, 'gup': 18, 'egy_low': 138.5646, 'J':4, 'A':0.000000283014},
 '9_8': {'freq': 23657.4710, 'gup': 38, 'egy_low': 654.8534, 'J':9, 'A':0.00000024},
 '10_9': {'freq': 24205.2870, 'gup': 84, 'egy_low': 789.8878, 'J':10, 'A':0.00000026},
 '5_5': {'freq': 24532.9887, 'gup': 22, 'egy_low': 204.4758, 'J':5, 'A':0.00000031},
 '7_3': {'freq': 18017.3370, 'gup': 60, 'egy_low': 520.828585, 'J':7, 'A': 0.000000023936},
 '12_9': {'freq': 18127.106, 'gup': 100, 'egy_low': 1242.9744, 'J':12, 'A': 0.0000000779116},
 '11_8': {'freq': 18162.353, 'gup': 46, 'egy_low': 1068.9786, 'J':11, 'A': 7.336628e-8},
# '13_10': {'freq': 18177.808, 'gup': 54, 'egy_low': 1429.1181, 'J':13, 'A': 8.28738e-08},
 '10_7': {'freq': 18285.434, 'gup': 42, 'egy_low': 907.172, 'J':10, 'A': 6.89187e-08},
 '6_1': {'freq': 18391.562, 'gup': 26, 'egy_low': 411.831, 'J':6, 'A': 3.77268e-09},
# '9_6': {'freq': 18499.39, 'gup': 76, 'egy_low': 757.5921, 'J': 9, 'A': 6.417888e-08},
 '8_5': {'freq': 18808.507, 'gup': 34, 'egy_low': 620.2723, 'J': 8, 'A': 5.860427e-8},
 '6_2': {'freq': 18884.695, 'gup': 26, 'egy_low': 400.8545, 'J': 6, 'A': 1.631537e-8},
 '7_4': {'freq': 19218.465, 'gup': 30, 'egy_low': 495.2418, 'J': 7, 'A': 5.1470227e-08},
 '6_3': {'freq': 19757.538, 'gup': 52, 'egy_low': 382.5251, 'J': 6, 'A': 4.194152e-08},
 '5_2': {'freq': 20371.45, 'gup': 22, 'egy_low': 282.1438, 'J': 5, 'A': 2.8586723e-08},
 '5_4': {'freq': 22653.022, 'gup': 22, 'egy_low': 237.8593, 'J': 5, 'A': 1.563196e-07},
 '4_3': {'freq': 22688.312, 'gup': 36, 'egy_low': 164.5377, 'J': 4, 'A': 1.326475e-07},
 '6_5': {'freq': 22732.429, 'gup': 26, 'egy_low': 323.5756, 'J': 6, 'A': 1.76081e-07},
 '3_2': {'freq': 22834.1851, 'gup': 14, 'egy_low': 103.6287, 'J': 3, 'A': 1.0018499e-07},
 '7_6': {'freq': 22924.94, 'gup': 60, 'egy_low': 421.6649, 'J': 7, 'A': 1.946708e-07},
 '8_7': {'freq': 23232.238, 'gup': 34, 'egy_low': 532.101, 'J': 8, 'A': 2.1403227e-07},
}

calibration = {}
calibration['1_1'] = {'exp': 2.4e-04, 'calc': 0.0000383}
calibration['2_2'] = {'exp': 7.0e-04, 'calc': 0.0000743}
calibration['3_3'] = {'exp': 45.2e-04, 'calc': 0.000194}
calibration['4_4'] = {'exp': 22.8e-04, 'calc': 0.000105}
# corrected 
#calibration['1_1'] = {'exp': 13.3e-04, 'calc': 0.0000383}
#calibration['2_2'] = {'exp': 31.8e-04, 'calc': 0.0000743}
#calibration['3_3'] = {'exp': 100.4e-04, 'calc': 0.000194}
#calibration['4_4'] = {'exp': 71.3e-04, 'calc': 0.000105}



# data 1
nh3['1_1']['intensity'] = 1.8e-04 
nh3['2_2']['intensity'] = 9.8e-04 
nh3['3_3']['intensity'] = 32.0e-04 
nh3['4_4']['intensity'] = 13.1e-04 

# data 2
#nh3['1_1']['intensity'] = 1.6e-04 
#nh3['2_2']['intensity'] = 13.3e-04 
#nh3['3_3']['intensity'] = 38.0e-04 
#nh3['4_4']['intensity'] = 17.7e-04 

# data 3
nh3['1_1']['intensity'] = 2.0e-04 
nh3['2_2']['intensity'] = 18.5e-04 
nh3['3_3']['intensity'] = 44.3e-04 
nh3['4_4']['intensity'] = 26.5e-04

#data 4
#nh3['1_1']['intensity'] = 3.0e-04 
#nh3['2_2']['intensity'] = 22.0e-04 
#nh3['3_3']['intensity'] = 49.0e-04 
#nh3['4_4']['intensity'] = 32.8e-04 

# data 5
#nh3['1_1']['intensity'] = 6.0e-04 
#nh3['2_2']['intensity'] = 30.2e-04 
#nh3['3_3']['intensity'] = 59.3e-04 
#nh3['4_4']['intensity'] = 26.1e-04 

# data 6
nh3['1_1']['intensity'] = 3.5e-04 
nh3['2_2']['intensity'] = 12.8e-04 
nh3['3_3']['intensity'] = 20.9e-04 
nh3['4_4']['intensity'] = 4.8e-04 

#data 300K
#nh3['1_1']['intensity'] = 2.4e-04 
#nh3['2_2']['intensity'] = 7.0e-04 
#nh3['3_3']['intensity'] = 45.2e-04 
#nh3['4_4']['intensity'] = 22.8e-04 

# data 1
nh3['1_1']['intensity'] = 10.0e-04 
nh3['2_2']['intensity'] = 44.5e-04 
nh3['3_3']['intensity'] = 71.1e-04 
nh3['4_4']['intensity'] = 40.9e-04 

# data 2
nh3['1_1']['intensity'] = 8.9e-04 
nh3['2_2']['intensity'] = 60.5e-04 
nh3['3_3']['intensity'] = 84.4e-04 
nh3['4_4']['intensity'] = 55.3e-04 

# data 3
#nh3['1_1']['intensity'] = 11.1e-04 
#nh3['2_2']['intensity'] = 84.1e-04 
#nh3['3_3']['intensity'] = 98.4e-04 
#nh3['4_4']['intensity'] = 82.8e-04

#data 4
#nh3['1_1']['intensity'] = 16.7e-04 
#nh3['2_2']['intensity'] = 100.0e-04 
#nh3['3_3']['intensity'] = 108.9e-04 
#nh3['4_4']['intensity'] = 102.5e-04 

# data 5
#nh3['1_1']['intensity'] = 33.3e-04 
#nh3['2_2']['intensity'] = 137.3e-04 
#nh3['3_3']['intensity'] = 131.8e-04 
#nh3['4_4']['intensity'] = 81.6e-04 

# data 6
#nh3['1_1']['intensity'] = 19.4e-04 
#nh3['2_2']['intensity'] = 58.2e-04 
#nh3['3_3']['intensity'] = 46.4e-04 
#nh3['4_4']['intensity'] = 15.0e-04 

#data 300K
#nh3['1_1']['intensity'] = 13.3e-04 
#nh3['2_2']['intensity'] = 31.8e-04 
#nh3['3_3']['intensity'] = 100.4e-04 
#nh3['4_4']['intensity'] = 73.3e-04 




