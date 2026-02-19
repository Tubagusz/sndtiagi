"""
FTTH Component Definitions
Defines DXF block shapes for FTTH network components.
Each component is a reusable block that can be inserted at any coordinate.
"""
import ezdxf
from ezdxf import colors
import math


def create_ftth_blocks(doc):
    """
    Create all FTTH component blocks in the DXF document.
    
    Args:
        doc: ezdxf DXF document
    """
    _create_tiang_block(doc)
    _create_odp_block(doc)
    _create_odc_block(doc)
    _create_olt_block(doc)
    _create_closure_block(doc)
    _create_otp_block(doc)
    _create_homepass_block(doc)


def _create_tiang_block(doc):
    """Create Tiang (Pole) block - Circle with cross."""
    blk = doc.blocks.new(name='TIANG')
    radius = 1.5
    
    # Outer circle
    blk.add_circle(
        center=(0, 0),
        radius=radius,
        dxfattribs={'layer': 'TIANG', 'color': 4}
    )
    
    # Cross lines inside
    blk.add_line(
        start=(-radius * 0.7, 0),
        end=(radius * 0.7, 0),
        dxfattribs={'layer': 'TIANG', 'color': 4}
    )
    blk.add_line(
        start=(0, -radius * 0.7),
        end=(0, radius * 0.7),
        dxfattribs={'layer': 'TIANG', 'color': 4}
    )


def _create_odp_block(doc):
    """Create ODP (Optical Distribution Point) block - Rectangle with text."""
    blk = doc.blocks.new(name='ODP')
    w, h = 4, 3
    
    # Rectangle
    points = [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2), (-w/2, -h/2)]
    blk.add_lwpolyline(
        points,
        dxfattribs={'layer': 'ODP', 'color': 3}
    )
    
    # Inner rectangle (double border)
    iw, ih = w - 0.5, h - 0.5
    inner_points = [(-iw/2, -ih/2), (iw/2, -ih/2), (iw/2, ih/2), (-iw/2, ih/2), (-iw/2, -ih/2)]
    blk.add_lwpolyline(
        inner_points,
        dxfattribs={'layer': 'ODP', 'color': 3}
    )
    
    # Text label
    blk.add_text(
        'ODP',
        height=1.0,
        dxfattribs={
            'layer': 'ODP',
            'color': 3,
            'halign': ezdxf.const.CENTER,
            'valign': ezdxf.const.MIDDLE,
            'insert': (0, 0),
            'align_point': (0, 0),
        }
    )


def _create_odc_block(doc):
    """Create ODC (Optical Distribution Cabinet) block - Larger rectangle with text."""
    blk = doc.blocks.new(name='ODC')
    w, h = 6, 4
    
    # Outer rectangle
    points = [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2), (-w/2, -h/2)]
    blk.add_lwpolyline(
        points,
        dxfattribs={'layer': 'ODC', 'color': 2}
    )
    
    # Double border
    iw, ih = w - 0.6, h - 0.6
    inner_points = [(-iw/2, -ih/2), (iw/2, -ih/2), (iw/2, ih/2), (-iw/2, ih/2), (-iw/2, -ih/2)]
    blk.add_lwpolyline(
        inner_points,
        dxfattribs={'layer': 'ODC', 'color': 2}
    )
    
    # Text label
    blk.add_text(
        'ODC',
        height=1.2,
        dxfattribs={
            'layer': 'ODC',
            'color': 2,
            'halign': ezdxf.const.CENTER,
            'valign': ezdxf.const.MIDDLE,
            'insert': (0, 0),
            'align_point': (0, 0),
        }
    )


def _create_olt_block(doc):
    """Create OLT (Optical Line Terminal) block - Diamond shape."""
    blk = doc.blocks.new(name='OLT')
    s = 4  # size
    
    # Diamond shape
    points = [(0, s), (s, 0), (0, -s), (-s, 0), (0, s)]
    blk.add_lwpolyline(
        points,
        dxfattribs={'layer': 'OLT', 'color': 6}
    )
    
    # Text label
    blk.add_text(
        'OLT',
        height=1.2,
        dxfattribs={
            'layer': 'OLT',
            'color': 6,
            'halign': ezdxf.const.CENTER,
            'valign': ezdxf.const.MIDDLE,
            'insert': (0, 0),
            'align_point': (0, 0),
        }
    )


def _create_closure_block(doc):
    """Create Splice Closure block - Hexagon shape."""
    blk = doc.blocks.new(name='CLOSURE')
    r = 1.5
    
    # Hexagon
    points = []
    for i in range(7):
        angle = math.radians(60 * i + 30)
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        points.append((x, y))
    
    blk.add_lwpolyline(
        points,
        dxfattribs={'layer': 'TIANG', 'color': 4}
    )


def _create_otp_block(doc):
    """Create OTP/ONT block - Small triangle."""
    blk = doc.blocks.new(name='OTP')
    s = 1.2
    
    # Triangle
    points = [(0, s), (s, -s/2), (-s, -s/2), (0, s)]
    blk.add_lwpolyline(
        points,
        dxfattribs={'layer': 'ODP', 'color': 3}
    )


def _create_homepass_block(doc):
    """Create Homepass block - Small magenta rectangle."""
    blk = doc.blocks.new(name='HOMEPASS')
    w, h = 3.5, 2.5
    
    # Rectangle
    points = [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2), (-w/2, -h/2)]
    blk.add_lwpolyline(
        points,
        dxfattribs={'layer': 'HOMEPASS_POINT', 'color': 6}
    )


# Block type mapping for easy lookup
BLOCK_MAP = {
    'tiang': 'TIANG',
    'odp': 'ODP',
    'odc': 'ODC',
    'olt': 'OLT',
    'closure': 'CLOSURE',
    'otp': 'OTP',
    'homepass': 'HOMEPASS',
}

# Component descriptions for AI context
COMPONENT_DESCRIPTIONS = {
    'tiang': 'Tiang/Pole - Support structure for aerial fiber cables',
    'odp': 'ODP (Optical Distribution Point) - Distribution box for fiber splitting',
    'odc': 'ODC (Optical Distribution Cabinet) - Cabinet housing passive splitters',
    'olt': 'OLT (Optical Line Terminal) - Active equipment at central office',
    'closure': 'Splice Closure - Enclosure for fiber splicing/joining',
    'otp': 'OTP/ONT (Optical Network Terminal) - Customer premises equipment',
    'kabel_feeder': 'Feeder Cable - Main trunk cable from OLT to distribution area',
    'kabel_distribusi': 'Distribution Cable - Cable from ODP to customer premises',
}
