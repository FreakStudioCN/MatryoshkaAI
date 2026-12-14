// Units: mm
panel_width = 50;
panel_height = 50.396;
corner_radius = 6;
panel_thickness = 0.8;
assembly_z = 20.05;
camera_x = 0;
camera_y = -10.002;
measured_lens_diameter = 0;
radial_clearance = 0.3;
preview_hole_diameter = 12;
button_hole_diameter = 4;
button_x = [-7.5, 7.6];
button_y = -18.702;
mount_hole_diameter = 3.2;
mount_holes = [[-19.0, 19.198], [19.0, 19.198], [-19.2, -19.802001], [19.254, -19.817]];
hole_diameter = measured_lens_diameter > 0
    ? measured_lens_diameter + 2 * radial_clearance
    : preview_hole_diameter;
$fn = 128;
translate([0, 0, assembly_z])
color([0.015, 0.015, 0.015])
linear_extrude(height = panel_thickness)
difference() {
    offset(r = corner_radius)
        square([panel_width - 2 * corner_radius,
                panel_height - 2 * corner_radius], center = true);
    translate([camera_x, camera_y]) circle(d = hole_diameter);
    for (p = mount_holes)
        translate(p) circle(d = mount_hole_diameter);
    for (x = button_x)
        translate([x, button_y]) circle(d = button_hole_diameter);
}
