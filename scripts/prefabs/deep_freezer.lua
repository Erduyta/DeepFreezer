require "prefabutil"
require "vector3"
require "util"

local assets=
{
	Asset("ANIM", "anim/deep_freezer.zip"),
}

local prefabs =
{
    "collapse_small",
    "alterguardianhatshard",
    "collapsed_treasurechest",
}

local WORK_LEFT = 3

local function clearitemslayers(inst)
    inst.AnimState:Hide("supp_1")
    inst.AnimState:Hide("supp_2")
    inst.AnimState:Hide("supp_3")
    inst.AnimState:Hide("supp_4")
end

local function getstatus(inst, viewer)
	return inst._chestupgrade_stacksize and "UPGRADED_STACKSIZE" or nil
end


local function updateitemslayers(inst)
    clearitemslayers(inst)
    local full_part = GetTableSize(inst.components.container.slots)/inst.components.container.numslots
    if full_part >= 0.25 then
        inst.AnimState:Show("supp_1")
    end
    if full_part >= 0.5 then
        inst.AnimState:Show("supp_2")
    end
    if full_part >= 0.75 then
        inst.AnimState:Show("supp_3")
    end
    if full_part >= 1 then
        inst.AnimState:Show("supp_4")
    end
end

local function onopen(inst)
    if not inst:HasTag("burnt") then
        inst.AnimState:PlayAnimation("open")
	    inst.SoundEmitter:PlaySound("dontstarve/wilson/chest_open")
    end
end 

local function onclose(inst)
    if not inst:HasTag("burnt") then
        inst.AnimState:PlayAnimation("close")
	    inst.AnimState:PushAnimation("closed", false)
	    inst.SoundEmitter:PlaySound("dontstarve/wilson/chest_close")
        updateitemslayers(inst)
    end
end 

local function onhammered(inst, worker)
    if inst.components.burnable ~= nil and inst.components.burnable:IsBurning() then
        inst.components.burnable:Extinguish()
    end
	inst.components.lootdropper:DropLoot()
	if inst.components.container ~= nil then
        inst.components.container:DropEverything()
    end
	inst.SoundEmitter:PlaySound("dontstarve/common/destroy_metal")
	inst:Remove()
end

local function onhit(inst, worker)
    if not inst:HasTag("burnt") then
	    inst.AnimState:PlayAnimation("hit")
        inst.components.container:DropEverything()
        updateitemslayers(inst)
        inst.AnimState:PushAnimation("closed", false)
        inst.components.container:Close()
    end
end

--------------------------------------------------------------------------
-- Upgraded freezer (infinite stacks). Mirrors the upgraded treasure chest in
-- the game's treasurechest.lua: whatever does not fit on the ground stays in a
-- collapsed pile instead of being deleted or spawned as hundreds of stacks.

local function ShouldCollapse(inst)
    local container = inst.components.container
    if container == nil or not container.infinitestacksize then
        return false
    end
    -- DropEverything(nil, true) has already run, so everything left is overstack.
    local overstacks = 0
    for _, item in pairs(container.slots) do
        local stackable = item.components.stackable
        if stackable ~= nil then
            overstacks = overstacks + math.ceil(stackable:StackSize() / (stackable.originalmaxsize or stackable.maxsize))
            if overstacks >= TUNING.COLLAPSED_CHEST_EXCESS_STACKS_THRESHOLD then
                return true
            end
        end
    end
    return false
end

local function ConvertToCollapsed(inst, droploot, burnt)
    if inst.components.burnable ~= nil and inst.components.burnable:IsBurning() then
        inst.components.burnable:Extinguish()
    end

    local x, y, z = inst.Transform:GetWorldPosition()
    if droploot then
        local fx = SpawnPrefab("collapse_small")
        fx.Transform:SetPosition(x, y, z)
        fx:SetMaterial("metal")
        if burnt then
            inst:AddTag("burnt")
            inst.components.lootdropper:DropLoot()
            inst:RemoveTag("burnt")
        else
            inst.components.lootdropper:DropLoot()
        end
    end

    inst.components.container:Close()
    inst.components.workable:SetWorkLeft(WORK_LEFT)

    local pile = SpawnPrefab("collapsed_treasurechest")
    pile.Transform:SetPosition(x, y, z)
    pile:SetChest(inst, burnt)
end

-- Returns true if the freezer has turned into a pile and must not be removed.
local function DropOrCollapse(inst, droploot, burnt)
    if inst.components.container == nil then
        return false
    end
    if ShouldCollapse(inst) then
        inst.components.container:DropEverythingUpToMaxStacks(TUNING.COLLAPSED_CHEST_MAX_EXCESS_STACKS_DROPS)
        if not inst.components.container:IsEmpty() then
            ConvertToCollapsed(inst, droploot, burnt)
            return true
        end
    else
        -- There may still be some overstacks, just not enough to collapse.
        inst.components.container:DropEverything()
    end
    return false
end

local function onhit_upgraded(inst, worker)
    if not inst:HasTag("burnt") then
        inst.AnimState:PlayAnimation("hit")
        if inst.components.container ~= nil then
            inst.components.container:DropEverything(nil, true)
            updateitemslayers(inst)
            inst.components.container:Close()
        end
        inst.AnimState:PushAnimation("closed", false)
    end
end

local function onhammered_upgraded(inst, worker)
    if not DropOrCollapse(inst, true, false) then
        onhammered(inst, worker)
    end
end

local function onrestoredfromcollapsed(inst)
    inst.AnimState:PlayAnimation("place")
    inst.AnimState:PushAnimation("closed", false)
    updateitemslayers(inst)
    inst.SoundEmitter:PlaySound("dontstarve/common/icebox_craft")
end

local function onburnt(inst)
    inst.components.upgradeable.upgradetype = nil
    inst.components.inspectable.getstatus = nil

    if inst.components.container ~= nil then
        inst.components.container:DropEverything(nil, true)
    end
    if not DropOrCollapse(inst, true, true) then
        DefaultBurntStructureFn(inst)
    end
end

local function ondeconstructstructure(inst, caster)
    if inst.components.upgradeable.numupgrades > 0 then
        inst.components.lootdropper:SpawnLootPrefab("alterguardianhatshard")
    end
    inst.no_delete_on_deconstruct = DropOrCollapse(inst, false, false) or nil
end

local function OnUpgrade(inst, performer, upgraded_from_item)
    local numupgrades = inst.components.upgradeable.numupgrades
    if numupgrades == 1 then
        inst._chestupgrade_stacksize = true
        if inst.components.container ~= nil then -- NOTES(JBK): The container component goes away in the burnt load but we still want to apply builds.
            inst.components.container:Close()
            inst.components.container:EnableInfiniteStackSize(true)
            inst.components.inspectable.getstatus = getstatus
        end
    end
    inst.components.upgradeable.upgradetype = nil

    if inst.components.lootdropper ~= nil then
        inst.components.lootdropper:SetLoot({ "alterguardianhatshard" })
    end
    inst.components.workable:SetOnWorkCallback(onhit_upgraded)
    inst.components.workable:SetOnFinishCallback(onhammered_upgraded)
    inst:ListenForEvent("restoredfromcollapsed", onrestoredfromcollapsed)
end

local function onbuilt(inst)
	inst.AnimState:PlayAnimation("place")
	inst.AnimState:PushAnimation("closed", false)
    updateitemslayers(inst)
    inst.SoundEmitter:PlaySound("dontstarve/common/icebox_craft")
end

local function onsave(inst, data)
    if inst:HasTag("burnt") or (inst.components.burnable ~= nil and inst.components.burnable:IsBurning()) then
        data.burnt = true
    end
end

local function onload(inst, data)
    if inst.components.upgradeable ~= nil and inst.components.upgradeable.numupgrades > 0 then
        OnUpgrade(inst)
    end
    if data ~= nil and data.burnt then
        inst.components.burnable.onburnt(inst)
    else
        updateitemslayers(inst)
    end
end

local function fn(Sim)
	local inst = CreateEntity()
    inst.entity:AddTransform()
	inst.entity:AddAnimState()
	inst.entity:AddSoundEmitter()
	inst.entity:AddNetwork()
    -- inst:SetDeploySmartRadius(0.75)
    -- MakeObstaclePhysics(inst, 0.2)

	local minimap = inst.entity:AddMiniMapEntity()
	minimap:SetIcon( "deep_freezer.tex" )


    

    inst.AnimState:SetBank("deep_freezer")
    inst.AnimState:SetBuild("deep_freezer")
    inst.AnimState:PlayAnimation("closed", true)
    clearitemslayers(inst) -- empty until something is put inside

    inst:AddTag("structure")

    inst.entity:SetPristine()	
    
    if not TheWorld.ismastersim then
        return inst
    end

    inst:AddComponent("inspectable")

    inst:AddComponent("container")
    inst.components.container:WidgetSetup("deep_freezer")
    inst.components.container.skipclosesnd = true
    inst.components.container.skipopensnd = true

    
    inst.components.container.onopenfn = onopen
    inst.components.container.onclosefn = onclose
    
    inst:AddComponent("lootdropper")

    local upgradeable = inst:AddComponent("upgradeable")
    upgradeable.upgradetype = UPGRADETYPES.CHEST
    upgradeable:SetOnUpgradeFn(OnUpgrade)

    inst.OnSave = onsave
    inst.OnLoad = onload

    inst:AddTag("fridge")
    inst:AddComponent("preserver")
    inst.components.preserver:SetPerishRateMultiplier(0)
    MakeMediumBurnable(inst, nil, nil, true)
    inst.components.burnable:SetOnBurntFn(onburnt)
    inst:AddComponent("workable")
    inst.components.workable:SetWorkAction(ACTIONS.HAMMER)
    inst.components.workable:SetWorkLeft(WORK_LEFT)
    inst.components.workable:SetOnFinishCallback(onhammered)
    inst.components.workable:SetOnWorkCallback(onhit)
    inst:ListenForEvent("onbuilt", onbuilt)
    inst:ListenForEvent("ondeconstructstructure", ondeconstructstructure)
    return inst
end

return Prefab( "common/deep_freezer", fn, assets, prefabs),
    --MakePlacer("common/deep_freezer_placer", "icebox", "ice_box", "closed")
	MakePlacer("common/deep_freezer_placer", "deep_freezer", "deep_freezer", "closed")

