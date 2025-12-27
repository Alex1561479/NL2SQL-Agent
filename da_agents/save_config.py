GRAPH_SAVE_DIR = "./outputs"
REPORT_SAVE_DIR = "./outputs"

import os
if not os.path.exists(GRAPH_SAVE_DIR):
    os.makedirs(GRAPH_SAVE_DIR) 
if not os.path.exists(REPORT_SAVE_DIR):
    os.makedirs(REPORT_SAVE_DIR)