"""Presentation-only Analyze dropdown catalog.

The mapping preserves the existing chart/action codes so it does not touch
measurements, scientific methods, or the data table. No Tk dependency.
"""
from __future__ import annotations

from collections import namedtuple

AnalyzeItem = namedtuple('AnalyzeItem', 'section label kind code')


def _items(*entries):
    return tuple(AnalyzeItem(*entry) for entry in entries)


OPTIONS = {
    'WCA': _items(
        ('Contact angles', 'Angles vs sample', 'plot', 'WCA_EVO'),
        ('Contact angles', 'Distribution (Histogram)', 'plot', 'WCA_HIST'),
        ('Contact angles', 'Angles vs sample (Tree Points)', 'plot', 'WCA_EVO_TWO'),
    ),
    'HIS': _items(
        ('Measurements', 'Diameter vs. Time', 'plot', 'HIS_DIA_TIME'),
        ('Measurements', 'Base Diameter vs. Time', 'plot', 'HIS_DIA_BASE_TIME'),
        ('Measurements', 'CA vs. Time', 'plot', 'HIS_TIME_CA'),
        ('Measurements', 'Angles vs. Diameter', 'plot', 'HIS_ANG_DIA'),
        ('Measurements', 'Average Contact Angle vs Diameter', 'plot', 'HIS_DIA_CA'),
        ('Fits & comparisons', 'Contact Angles vs Diameter (FIT)', 'plot', 'HIS_ANG_DIA_FIT'),
        ('Fits & comparisons', 'Contact Angles vs Diameter (FIT & FILTER)', 'plot', 'HIS_ANG_DIA_FIT_FILTER'),
        ('Fits & comparisons', 'Multiple plots', 'plot', 'HIS_MULT'),
        ('Fits & comparisons', 'Multiple plots (FIT)', 'plot', 'HIS_MULT_FIT'),
        ('Diagnostics', 'WLS Full Diagnostic Panel', 'plot', 'HIS_WLS_PAINEL_COMPLETO'),
        ('Export', 'Generate Frames from Video', 'frames', ''),
        # WLS masked panel v1
        ('Export', 'Generate Masked Frames Panel', 'masked_frames', ''),
        ('Export', 'Generate Binary Frames Panel', 'binary_frames', ''),
    ),
    'DROP': _items(
        ('Measurements', 'Diameter vs. Time', 'plot', 'DROP_DIA'),
        ('Measurements', 'Beta vs Time', 'plot', 'DROP_BETA'),
        ('Measurements', 'Beta vs Diameter', 'plot', 'DROP_BETA_DIA'),
        ('Measurements', 'Maximum Beta vs Time', 'plot', 'DROP_BETA_MAX'),
        ('Fits & comparisons', 'Beta vs Time (FIT)', 'plot', 'DROP_BETA_MAX_FIT'),
        ('Fits & comparisons', 'Beta vs Time (Complete)', 'plot', 'DROP_BETA_MAX_FIT_BEFORE_AFTER'),
        ('Fits & comparisons', 'Diameter X Height X Time', 'plot', 'DROP_DIA_ALT'),
        ('Export', 'Generate Frames from Video', 'frames', ''),
        ('Export', 'Generate Masked Frames Panel', 'masked_frames', ''),
        ('Export', 'Generate Binary Frames Panel', 'binary_frames', ''),
    ),
    'SPRAY_IMPACT': _items(
        ('Measurements', 'Diameter vs. Time', 'plot', 'DROP_DIA_SPRAY'),
        ('Measurements', 'Beta vs Time', 'plot', 'DROP_BETA_SPRAY'),
        ('Measurements', 'Beta vs Diameter', 'plot', 'DROP_BETA_DIA_SPRAY'),
        ('Measurements', 'Maximum Beta vs Time', 'plot', 'DROP_BETA_MAX_SPRAY'),
        ('Fits & comparisons', 'Beta vs Time (FIT)', 'plot', 'DROP_BETA_MAX_FIT_SPRAY'),
        ('Fits & comparisons', 'Beta vs Time (Complete)', 'plot', 'DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY'),
        ('Fits & comparisons', 'Diameter X Height X Time', 'plot', 'DROP_DIA_ALT_SPRAY'),
        ('Spray diagnostics', 'Spray Cone Angle vs Time', 'plot', 'DROP_SPRAY_ANGLE'),
        ('Spray diagnostics', 'Secondary Droplet Size Distribution', 'plot', 'DROP_DROPLET_DIST'),
        ('Spray diagnostics', 'Secondary Droplet Count', 'plot', 'DROP_TOTAL_COUNT'),
        ('Secondary droplets', 'Secondary Droplets Diam. vs Time', 'plot', 'SECONDARY_DIAM_TIME'),
        ('Secondary droplets', 'Secondary Droplets Histogram', 'plot', 'SECONDARY_HISTOGRAM'),
        ('Secondary droplets', 'Secondary Droplet Trajectories (by ID)', 'plot', 'SECONDARY_TRACKS'),
        ('Secondary droplets', 'Maximum Diameter per Droplet', 'plot', 'SECONDARY_MAX_DIAMETER'),
        ('Export', 'Generate Frames from Video', 'frames', ''),
        ('Export', 'Generate Masked Frames Panel', 'masked_frames', ''),
        ('Export', 'Generate Binary Frames Panel', 'binary_frames', ''),
    ),
}


def items_for_mode(mode: str | None, search: str = '', *, stage: int | None = None) -> tuple[AnalyzeItem, ...]:
    """Return chart menu items for a mode, optionally filtered by text."""
    items = OPTIONS.get(mode, ())
    if stage is not None:
        if stage < 1:
            items = ()
        else:
            export_image = AnalyzeItem('Export', 'Export Current Image', 'save_image', '')
            if stage == 1:
                items = (export_image,)
            else:
                # All previous plot and panel codes are preserved in their original order.
                data = AnalyzeItem('Data', 'View Data Table', 'data_table', '')
                export_data = AnalyzeItem('Export', 'Export Data', 'save_data', '')
                plots = tuple(item for item in items if item.kind == 'plot')
                panels = tuple(item._replace(section='Frame panels') for item in items if item.kind != 'plot')
                items = (data,) + plots + panels + (export_data, export_image)
    words = search.casefold().split()
    if not words:
        return items
    return tuple(item for item in items if all(
        word in (item.section + ' ' + item.label).casefold()
        for word in words
    ))
