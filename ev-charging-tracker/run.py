#!/usr/bin/env python3
"""
Main entry point for EV Charging Tracker application.
"""

import os
import sys

# Add src directory to path
src_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
sys.path.insert(0, src_dir)

from app import run_app

if __name__ == '__main__':
    run_app()
