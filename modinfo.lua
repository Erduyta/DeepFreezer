name = "Deep freezer"
description =
"Adds deep dark fantasy freezer to the game!\nA new end game refrigerator that stops food spoilage.\nFrom 4 to 25 slots (12 by default) and two interface styles, see the mod settings."
author = "Erdutya & Buu"
version = "1.1.0"

api_version = 10

priority = 1
dst_compatible = true
all_clients_require_mod = true
client_only_mod = false

icon_atlas = "deep_freezer.xml"
icon = "deep_freezer.tex"

configuration_options =
{
	{
		name = "RECIPE",
		label = "Recipe difficulty",
		hover = "Adjust the recipe.",
		options = {
			{ description = "Normal",         data = 0, hover = "2 cutstones; 4 bundle wraps; 1 blue gem;" },
			{ description = "Hard (2 gears)", data = 1, hover = "2 cutstones; 6 bundle wraps; 2 gears;" },
			{ description = "Hard (4 gears)", data = 2, hover = "2 cutstones; 6 bundle wraps; 4 gears;" },
			{ description = "Hard (8 gears)", data = 3, hover = "2 cutstones; 6 bundle wraps; 8 gears;" },
			{ description = "Post-lunar",     data = 4, hover = "1 restrained static; 2 gears; 4 scraps;" }
		},
		default = 0,
	},
	{
		name = "CAPACITY",
		label = "Freezer capacity",
		hover = "How many slots the freezer has. If you make it smaller, items that no longer fit drop on the ground.",
		options = {
			{ description = "2x2 (4 slots)",   data = "2x2",      hover = "Tiny freezer, 4 slots." },
			{ description = "2x3 (6 slots)",   data = "2x3",      hover = "Small freezer, 6 slots." },
			{ description = "3x3 (9 slots)",   data = "3x3",      hover = "Same as a chest, 9 slots." },
			{ description = "3x4 (12 slots)",  data = "standard", hover = "Default capacity, 12 slots." },
			{ description = "4x4 (16 slots)",  data = "4x4",      hover = "Large freezer, 16 slots." },
			{ description = "5x4 (20 slots)",  data = "huge",     hover = "Huge freezer, 20 slots." },
			{ description = "5x5 (25 slots)",  data = "5x5",      hover = "Biggest freezer, 25 slots." },
		},
		default = "standard",
	},
	{
		name = "UI_SKIN",
		label = "Interface style",
		hover = "How the opened freezer looks.",
		options = {
			{ description = "Coffin",  data = "coffin",  hover = "Dark marble and ice, made for the Deep Freezer." },
			{ description = "Classic", data = "classic", hover = "The game's own chest frame." },
		},
		default = "coffin",
	},
}
