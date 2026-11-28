"""Render all three performances from the self-contained packaged footage + track."""
from pathlib import Path
from production.build import render
ROOT=Path(__file__).resolve().parent
for mode in ('exit','ron','worker'):
    result=render(mode,ROOT/'assets/base_episode_24m48s.mp4',ROOT/'review'/f'reproduce_{mode}',
                  seconds=671,music=ROOT/'assets/Hi_Ducky_v11.m4a')
    print(mode,result['output'],result['output_probe']['duration'])
