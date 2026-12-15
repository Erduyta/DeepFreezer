PrefabFiles =
{
    "deep_freezer",
}

-- "standard" and "huge" are the ids from 1.0.4, kept so saved settings still work.
local CAPACITY_PRESETS = {
    ["2x2"]  = { cols = 2, rows = 2, classic = "ui_chest_2x2" },
    ["2x3"]  = { cols = 2, rows = 3 },
    ["3x3"]  = { cols = 3, rows = 3, classic = "ui_chest_3x3" },
    standard = { cols = 3, rows = 4, classic = "ui_chester_shadow_3x4" },
    ["4x4"]  = { cols = 4, rows = 4 },
    huge     = { cols = 5, rows = 4 },
    ["5x5"]  = { cols = 5, rows = 5 },
}
local preset = CAPACITY_PRESETS[GetModConfigData("CAPACITY")] or CAPACITY_PRESETS.standard
local skin = GetModConfigData("UI_SKIN") == "classic" and "classic" or "coffin"

-- The classic frame uses the game's own panel where the game has one for that grid;
-- every other panel is built by ui_sources/build_ui.py.
local panel = skin == "classic" and preset.classic
    or string.format("ui_deepfreezer_%s_%dx%d", skin, preset.cols, preset.rows)

Assets =
{
    Asset("IMAGE", "minimap/deep_freezer.tex"),
    Asset("ATLAS", "minimap/deep_freezer.xml"),
    Asset("ATLAS", "images/inventoryimages/deep_freezer.xml"),
    Asset("ANIM", "anim/" .. panel .. ".zip"),
}

AddMinimapAtlas("minimap/deep_freezer.xml")

STRINGS = GLOBAL.STRINGS
RECIPETABS = GLOBAL.RECIPETABS
TECH = GLOBAL.TECH

GLOBAL.STRINGS.NAMES.DEEP_FREEZER = "Deep Freezer"
STRINGS.RECIPE_DESC.DEEP_FREEZER = 'Make your food go "brrrr..."'
GLOBAL.STRINGS.CHARACTERS.GENERIC.DESCRIBE.DEEP_FREEZER = "Fresh food, but cold!"

local recipe_difficulty = GetModConfigData("RECIPE")

if recipe_difficulty == 0 then
    AddRecipe2("deep_freezer",
        {
            Ingredient("cutstone", 2),
            Ingredient("bundlewrap", 4),
            Ingredient("bluegem", 1),
        },
        TECH.NONE,
        {
            atlas = "images/inventoryimages/deep_freezer.xml",
            image = "deep_freezer.tex",
            placer = "common/deep_freezer_placer",
            min_spacing = 1.5
        },
        { "CONTAINERS" }
    )
end
if recipe_difficulty == 1 then
    AddRecipe2("deep_freezer",
        {
            Ingredient("cutstone", 2),
            Ingredient("bundlewrap", 6),
            Ingredient("gears", 2),
        },
        TECH.NONE,
        {
            atlas = "images/inventoryimages/deep_freezer.xml",
            image = "deep_freezer.tex",
            placer = "common/deep_freezer_placer",
            min_spacing = 1.5
        },
        { "CONTAINERS" }
    )
end
if recipe_difficulty == 2 then
    AddRecipe2("deep_freezer",
        {
            Ingredient("cutstone", 2),
            Ingredient("bundlewrap", 6),
            Ingredient("gears", 4),
        },
        TECH.NONE,
        {
            atlas = "images/inventoryimages/deep_freezer.xml",
            image = "deep_freezer.tex",
            placer = "common/deep_freezer_placer",
            min_spacing = 1.5
        },
        { "CONTAINERS" }
    )
end
if recipe_difficulty == 3 then
    AddRecipe2("deep_freezer",
        {
            Ingredient("cutstone", 2),
            Ingredient("bundlewrap", 6),
            Ingredient("gears", 8),
        },
        TECH.NONE,
        {
            atlas = "images/inventoryimages/deep_freezer.xml",
            image = "deep_freezer.tex",
            placer = "common/deep_freezer_placer",
            min_spacing = 1.5
        },
        { "CONTAINERS" }
    )
end
if recipe_difficulty == 4 then
    AddRecipe2("deep_freezer",
        {
            Ingredient("wagpunk_bits", 4),
            Ingredient("moonstorm_static_item", 1),
            Ingredient("gears", 2),
        },
        TECH.NONE,
        {
            atlas = "images/inventoryimages/deep_freezer.xml",
            image = "deep_freezer.tex",
            placer = "common/deep_freezer_placer",
            min_spacing = 1.5
        },
        { "CONTAINERS" }
    )
end

-- Centred cols x rows grid, 75 px step (same as the game's chests).
local Vector3 = GLOBAL.Vector3
local SLOT = 75
local slotpos = {}
for y = 0, preset.rows - 1 do
    for x = 0, preset.cols - 1 do
        table.insert(slotpos, Vector3(
            SLOT * x - SLOT * (preset.cols - 1) / 2,
            SLOT * (preset.rows - 1) / 2 - SLOT * y,
            0
        ))
    end
end

-- Registered the way the game registers its own containers, so containers.widgetsetup
-- stays untouched and other mods' containers are not affected.
local containers = GLOBAL.require("containers")
containers.params.deep_freezer =
{
    widget =
    {
        slotpos = slotpos,
        animbank = panel,
        animbuild = panel,
        pos = Vector3(0, preset.rows > 4 and 210 or 220, 0),
        side_align_tip = 160,
    },
    type = "chest",
}
containers.MAXITEMSLOTS = math.max(containers.MAXITEMSLOTS, #slotpos)
