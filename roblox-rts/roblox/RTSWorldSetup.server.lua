--[[
	RTSWorldSetup (Script -> ServerScriptService)

	Run once per server start. Expects:
	  workspace.MainIsland      (imported MainIsland.fbx)
	  workspace.PlayerIslands   (imported PlayerIslands.fbx)
	  ReplicatedStorage.RTSData (Folder with NavBlockersData, IslandsData, WarFXData, NavGridData ModuleScripts)

	What it does
	  1. Aligns each imported model with its ALIGN_* markers (fixes importer offset, unit scale and axes).
	  2. Map meshes: anchored, no collision for anyone (players walk through buildings, rubble, props).
	     Ground / piers keep collision so everybody can stand on the islands.
	  3. Collision groups: Players, Troops, TroopBlockers.
	     TroopBlockers collide ONLY with Troops -> buildings, wrecks, craters block units, never players.
	  4. Creates the invisible troop blocker boxes from NavBlockersData.
	  5. Fills the sea with Terrain water and sets a war-haze atmosphere.

	The same alignment also works in edit mode: paste this file into the Command Bar to preview.
]]

local Players = game:GetService("Players")
local PhysicsService = game:GetService("PhysicsService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Lighting = game:GetService("Lighting")

local DATA = ReplicatedStorage:WaitForChild("RTSData")
local NavBlockers = require(DATA:WaitForChild("NavBlockersData"))

local SOLID_NAMES = { "MainIsland_Ground", "Harbor_Piers" } -- plus every "P<n>_Ground"

---------------------------------------------------------------- collision groups
local function registerGroups()
	for _, name in ipairs({ "Players", "Troops", "TroopBlockers" }) do
		pcall(function()
			PhysicsService:RegisterCollisionGroup(name)
		end)
	end
	PhysicsService:CollisionGroupSetCollidable("TroopBlockers", "Default", false)
	PhysicsService:CollisionGroupSetCollidable("TroopBlockers", "Players", false)
	PhysicsService:CollisionGroupSetCollidable("TroopBlockers", "TroopBlockers", false)
	PhysicsService:CollisionGroupSetCollidable("TroopBlockers", "Troops", true)
	PhysicsService:CollisionGroupSetCollidable("Players", "Troops", false) -- players walk through units too
end

---------------------------------------------------------------- alignment
local function findMarker(model, name)
	for _, d in ipairs(model:GetDescendants()) do
		if d:IsA("BasePart") and d.Name:sub(1, #name) == name then
			return d
		end
	end
	return nil
end

local function align(model)
	local o, x, y = findMarker(model, "ALIGN_Origin"), findMarker(model, "ALIGN_X10"), findMarker(model, "ALIGN_Y10")
	if not (o and x and y) then
		warn(model.Name .. ": ALIGN markers not found, skipping alignment")
		return
	end
	-- 1) scale so the markers are 10 studs apart
	local dist = (x.Position - o.Position).Magnitude
	if math.abs(dist - 10) > 0.05 then
		model.WorldPivot = CFrame.new(o.Position)
		model:ScaleTo(model:GetScale() * (10 / dist))
	end
	-- 2) rotate/translate so Origin -> (0,0,0), X10 -> +X, Y10 (Blender +Y) -> Roblox -Z
	local ex = (x.Position - o.Position).Unit
	local ez = -(y.Position - o.Position).Unit
	local ey = ez:Cross(ex)
	if ey.Y < 0.9 then
		warn(model.Name .. ": imported axes look unusual (up = " .. tostring(ey) .. "), correcting")
	end
	local current = CFrame.fromMatrix(o.Position, ex, ey, ez)
	model:PivotTo(current:Inverse() * model:GetPivot())
	for _, m in ipairs({ o, x, y }) do
		m.Transparency = 1
		m.CanCollide = false
		m.CanQuery = false
	end
	print(("%s aligned (marker distance was %.2f studs)"):format(model.Name, dist))
end

---------------------------------------------------------------- map part settings
local function isSolid(name)
	for _, n in ipairs(SOLID_NAMES) do
		if name:sub(1, #n) == n then
			return true
		end
	end
	return name:match("^P%d_Ground") ~= nil
end

local function configureMap(model)
	local n, solid = 0, 0
	for _, p in ipairs(model:GetDescendants()) do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.Massless = true
			p.CanTouch = false
			if isSolid(p.Name) then
				p.CanCollide = true
				p.CanQuery = true
				solid += 1
			else
				p.CanCollide = false -- players walk through all buildings and decoration
				p.CanQuery = false
			end
			if p.Name:match("^Roads") or p.Name:match("^Ground_Decals") then
				p.CastShadow = false
			end
			n += 1
		end
	end
	print(("%s: %d parts (%d walkable ground parts)"):format(model.Name, n, solid))
end

---------------------------------------------------------------- troop blockers
local function buildTroopBlockers()
	local old = workspace:FindFirstChild("TroopNavigation")
	if old then
		old:Destroy()
	end
	local folder = Instance.new("Folder")
	folder.Name = "TroopNavigation"
	for _, b in ipairs(NavBlockers) do
		local p = Instance.new("Part")
		p.Name = "Block_" .. b.Kind
		p.Size = b.Size
		p.CFrame = CFrame.new(b.Position) * CFrame.Angles(0, math.rad(b.RotY), 0)
		p.Anchored = true
		p.Transparency = 1
		p.CanCollide = true
		p.CanTouch = false
		p.CanQuery = true
		p.CastShadow = false
		p.CollisionGroup = "TroopBlockers"
		p:SetAttribute("NavKind", b.Kind)
		p.Parent = folder
	end
	folder.Parent = workspace
	print(("TroopNavigation: %d troop-only blockers"):format(#NavBlockers))
end

---------------------------------------------------------------- world
local function buildWorld()
	local t = workspace.Terrain
	t:FillBlock(CFrame.new(0, -10, 0), Vector3.new(2048, 20, 2048), Enum.Material.Water) -- sea surface at Y = 0
	t.WaterColor = Color3.fromRGB(46, 72, 78)
	t.WaterTransparency = 0.35
	t.WaterWaveSize = 0.08
	t.WaterWaveSpeed = 6

	Lighting.ClockTime = 16.2
	Lighting.Brightness = 2.2
	Lighting.OutdoorAmbient = Color3.fromRGB(128, 122, 112)
	local atmo = Lighting:FindFirstChildOfClass("Atmosphere") or Instance.new("Atmosphere")
	atmo.Density = 0.38
	atmo.Haze = 1.8
	atmo.Color = Color3.fromRGB(190, 178, 160)
	atmo.Decay = Color3.fromRGB(110, 98, 86)
	atmo.Parent = Lighting
	local cc = Lighting:FindFirstChild("WarGrade") or Instance.new("ColorCorrectionEffect")
	cc.Name = "WarGrade"
	cc.Saturation = -0.15
	cc.Contrast = 0.08
	cc.TintColor = Color3.fromRGB(255, 244, 228)
	cc.Parent = Lighting
end

---------------------------------------------------------------- players -> "Players" group
local function setCharacterGroup(char)
	for _, p in ipairs(char:GetDescendants()) do
		if p:IsA("BasePart") then
			p.CollisionGroup = "Players"
		end
	end
	char.DescendantAdded:Connect(function(p)
		if p:IsA("BasePart") then
			p.CollisionGroup = "Players"
		end
	end)
end

registerGroups()
for _, name in ipairs({ "MainIsland", "PlayerIslands" }) do
	local m = workspace:FindFirstChild(name)
	if m then
		align(m)
		configureMap(m)
	else
		warn("workspace." .. name .. " not found - import the FBX and rename the model to " .. name)
	end
end
buildTroopBlockers()
buildWorld()
Players.PlayerAdded:Connect(function(plr)
	plr.CharacterAdded:Connect(setCharacterGroup)
	if plr.Character then
		setCharacterGroup(plr.Character)
	end
end)
for _, plr in ipairs(Players:GetPlayers()) do
	if plr.Character then
		setCharacterGroup(plr.Character)
	end
	plr.CharacterAdded:Connect(setCharacterGroup)
end
workspace:SetAttribute("RTSWorldReady", true)
