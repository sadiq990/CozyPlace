shader_type spatial;
render_mode ambient_light_disabled;
// Mixes one baked lightmap per light source with live levels from Atmosphere.
// Lightmaps hold outgoing radiance for a white surface, bounces included.

global uniform vec3 sky_light;
global uniform vec3 fire_light;
global uniform vec3 lamp_light;
global uniform float fire_level;
global uniform float atmosphere_time;

uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sky_map : filter_linear, repeat_disable;
uniform sampler2D fire_map : filter_linear, repeat_disable;
uniform sampler2D lamp_map : filter_linear, repeat_disable;
uniform vec3 fire_position = vec3(1.35, 0.56, 0.34);
uniform vec3 lamp_position = vec3(2.72, 1.03, 0.62);
uniform vec3 window_position = vec3(-0.1, 1.45, 1.9);
uniform float tile_size = 1.0; // Metres covered by one texture repeat.
uniform float normal_strength = 1.0;
uniform float ember_strength = 0.0;
uniform float shade_glow = 0.0;

varying vec3 world_position;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// How much the normal map turns the surface toward a source. The lightmap
// already holds the smooth part, so this only adds the fine relief.
float relief(vec3 detail, vec3 smooth_normal, vec3 to_source) {
	return clamp((dot(detail, to_source) + 0.4) / (max(dot(smooth_normal, to_source), 0.0) + 0.4), 0.35, 1.7);
}

float highlight(vec3 reflected, vec3 to_source, float roughness) {
	float sharpness = mix(90.0, 3.0, sqrt(roughness));
	return pow(max(dot(reflected, to_source), 0.0), sharpness) * (1.0 - roughness) * (1.0 - roughness);
}

float hash(vec3 p) {
	p = fract(p * 0.3183 + 0.1);
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float value_noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
			mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void fragment() {
	vec2 uv = UV / tile_size;
	vec4 surface = texture(albedo_map, uv);
	surface.rgb *= COLOR.rgb; // Every stone and board has its own tint.
	vec3 mapped = texture(normal_map, uv).xyz * 2.0 - 1.0;
	mapped.xy *= normal_strength;
	mapped.z = sqrt(max(1.0 - dot(mapped.xy, mapped.xy), 0.05));
	vec3 detail = normalize(TANGENT * mapped.x + BINORMAL * mapped.y + NORMAL * mapped.z);
	mat3 to_world = mat3(INV_VIEW_MATRIX);
	vec3 smooth_normal = normalize(to_world * NORMAL);
	detail = normalize(to_world * detail);

	vec3 to_sky = normalize(window_position - world_position);
	vec3 to_fire = normalize(fire_position - world_position);
	vec3 to_lamp = normalize(lamp_position - world_position);
	vec3 sky = texture(sky_map, UV2).rgb * sky_light;
	vec3 fire = texture(fire_map, UV2).rgb * fire_light;
	vec3 lamp = texture(lamp_map, UV2).rgb * lamp_light;

	vec3 light = sky * relief(detail, smooth_normal, to_sky)
			+ fire * relief(detail, smooth_normal, to_fire)
			+ lamp * relief(detail, smooth_normal, to_lamp);
	vec3 view = normalize(CAMERA_POSITION_WORLD - world_position);
	vec3 reflected = reflect(-view, detail);
	float fresnel = 0.04 + 0.5 * pow(1.0 - max(dot(view, detail), 0.0), 5.0);
	vec3 shine = sky * highlight(reflected, to_sky, surface.a)
			+ fire * highlight(reflected, to_fire, surface.a)
			+ lamp * highlight(reflected, to_lamp, surface.a);
	vec3 color = surface.rgb * light + shine * fresnel * 30.0;

	if (ember_strength > 0.0) {
		float near = 1.0 - smoothstep(0.12, 0.34, distance(world_position, fire_position - vec3(0.0, 0.17, 0.0)));
		// Charred wood: heat shows in thin cracks and on the undersides.
		float crack = 1.0 - abs(value_noise(world_position * vec3(34.0, 70.0, 70.0)) * 2.0 - 1.0);
		float breath = value_noise(world_position * 14.0 + vec3(0.0, -atmosphere_time * 0.16, atmosphere_time * 0.09));
		float under = clamp(0.35 - smooth_normal.y, 0.0, 1.0);
		float glow = near * (pow(crack, 9.0) * (0.35 + under) + under * under * 0.5) * smoothstep(0.2, 0.8, breath) * (0.35 + 0.65 * fire_level);
		float ash = value_noise(world_position * 120.0) * clamp(smooth_normal.y, 0.0, 1.0);
		color = mix(color, color * (0.10 + 0.25 * ash), near) + vec3(1.0, 0.11, 0.008) * glow * ember_strength * smoothstep(0.0, 0.12, fire_level);
	}
	if (shade_glow > 0.0) {
		float height = clamp((world_position.y - 0.92) / 0.22, 0.0, 1.0);
		color += surface.rgb * lamp_light * shade_glow * (0.45 + 0.55 * sin(height * PI));
	}
	ALBEDO = vec3(0.0);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	EMISSION = color;
}
