#!/usr/bin/env python3
"""Blender 5.2 native filmic compositor graph (subtle optical Fog Glow halation, zero fur clipping).

Uses Blender 5.2's `scene.compositing_node_group` + `CompositorNodeGlare(Type='FOG_GLOW')`
strictly in scene-referred linear ACEScg before the view transform (`AgX` / `ACES 2.0`),
giving the winter lantern flame, summer dusk fireflies, and sunlit water glints authentic
lens halation while preserving crisp white fur texture and 0% non-specular clipping (A7).
"""

from __future__ import annotations

import bpy


def build_filmic_compositor(scene: bpy.types.Scene) -> None:
    """Attach subtle physical Fog Glow optical bloom via Blender 5.2 compositing_node_group."""
    ng = bpy.data.node_groups.get("FoxFilmicCompositor") or bpy.data.node_groups.new("FoxFilmicCompositor", "CompositorNodeTree")
    ng.nodes.clear()
    # Ensure single Image output socket exists
    if not any(item.name == "Image" and item.in_out == "OUTPUT" for item in ng.interface.items_tree):
        ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    rl = ng.nodes.new("CompositorNodeRLayers")
    rl.location = (-400, 0)

    glare = ng.nodes.new("CompositorNodeGlare")
    glare.location = (0, 0)
    glare.inputs["Type"].default_value = "Fog Glow"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = 2.2
    glare.inputs["Smoothness"].default_value = 0.6
    glare.inputs["Clamp"].default_value = True
    glare.inputs["Maximum"].default_value = 6.0
    glare.inputs["Strength"].default_value = 0.14
    glare.inputs["Size"].default_value = 0.65

    out = ng.nodes.new("NodeGroupOutput")
    out.location = (360, 0)

    ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
    ng.links.new(glare.outputs["Image"], out.inputs["Image"])

    scene.compositing_node_group = ng
    scene.render.use_compositing = True
