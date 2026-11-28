--[[
	IslandOwnership (Script -> ServerScriptService)

	8 players, 8 islands. Each player who joins gets the first free island:
	  - workspace.Islands.Island_P<n>  (Folder) with attributes OwnerUserId, OwnerName, Color
	  - player attribute IslandId, spawn on their island's HQ pad
	  - island freed when the player leaves
	Players can only build/modify inside THEIR island's build zone. Every request is validated on the server:
	  ReplicatedStorage.RTSRemotes.RequestBuild:InvokeServer(position) -> ok, reason
	Extra joiners (9th+) spawn on the main island as spectators.
]]

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Islands = require(ReplicatedStorage:WaitForChild("RTSData"):WaitForChild("IslandsData"))

local folder = workspace:FindFirstChild("Islands") or Instance.new("Folder")
folder.Name = "Islands"
folder.Parent = workspace

local remotes = ReplicatedStorage:FindFirstChild("RTSRemotes") or Instance.new("Folder")
remotes.Name = "RTSRemotes"
remotes.Parent = ReplicatedStorage
local requestBuild = remotes:FindFirstChild("RequestBuild") or Instance.new("RemoteFunction")
requestBuild.Name = "RequestBuild"
requestBuild.Parent = remotes

local owners = {} -- islandId -> Player
local state = {}  -- islandId -> { folder, spawn, data }

for _, data in ipairs(Islands) do
	local f = folder:FindFirstChild("Island_P" .. data.Id) or Instance.new("Folder")
	f.Name = "Island_P" .. data.Id
	f:SetAttribute("IslandId", data.Id)
	f:SetAttribute("Color", data.Color)
	f:SetAttribute("OwnerUserId", 0)
	f:SetAttribute("OwnerName", "")
	f.Parent = folder

	local spawn = f:FindFirstChild("Spawn") or Instance.new("SpawnLocation")
	spawn.Name = "Spawn"
	spawn.Size = Vector3.new(6, 0.2, 6)
	spawn.CFrame = CFrame.new(data.Spawn + Vector3.new(0, 0.1, 0))
	spawn.Anchored = true
	spawn.Transparency = 1
	spawn.CanCollide = false
	spawn.Neutral = true -- players are sent here through Player.RespawnLocation
	spawn.Duration = 0
	local decal = spawn:FindFirstChildOfClass("Decal")
	if decal then
		decal:Destroy()
	end
	spawn.Parent = f
	state[data.Id] = { folder = f, spawn = spawn, data = data }
end

-- spectator spawn on the main island (central avenue) for players without an island
local mainSpawn = folder:FindFirstChild("MainIslandSpawn") or Instance.new("SpawnLocation")
mainSpawn.Name = "MainIslandSpawn"
mainSpawn.Size = Vector3.new(6, 0.2, 6)
mainSpawn.CFrame = CFrame.new(0, 2.25, 24)
mainSpawn.Anchored = true
mainSpawn.Transparency = 1
mainSpawn.CanCollide = false
mainSpawn.Neutral = true
mainSpawn.Duration = 0
mainSpawn.Parent = folder

local Service = {}

function Service.GetIslandOf(player)
	local id = player:GetAttribute("IslandId")
	return id and state[id] or nil
end

-- inside the square build zone of the island (XZ plane)
function Service.IsInBuildZone(islandData, position)
	local d = position - islandData.Center
	return math.abs(d.X) <= islandData.BuildZoneHalf and math.abs(d.Z) <= islandData.BuildZoneHalf
end

function Service.CanModify(player, position)
	local island = Service.GetIslandOf(player)
	if not island then
		return false, "You do not own an island"
	end
	for id, st in pairs(state) do
		if id ~= island.data.Id and (position - st.data.Center).Magnitude <= st.data.BoundaryRadius then
			return false, "That island belongs to another player"
		end
	end
	if not Service.IsInBuildZone(island.data, position) then
		return false, "You can only build inside your own island's build zone"
	end
	return true
end

requestBuild.OnServerInvoke = function(player, position)
	if typeof(position) ~= "Vector3" then
		return false, "Invalid position"
	end
	local ok, reason = Service.CanModify(player, position)
	return ok, reason -- future: place the requested structure here when ok
end

local function assign(player)
	for id = 1, #Islands do
		if not owners[id] then
			owners[id] = player
			local st = state[id]
			st.folder:SetAttribute("OwnerUserId", player.UserId)
			st.folder:SetAttribute("OwnerName", player.Name)
			player:SetAttribute("IslandId", id)
			player.RespawnLocation = st.spawn
			print(("%s owns island P%d"):format(player.Name, id))
			return
		end
	end
	player:SetAttribute("IslandId", nil)
	player.RespawnLocation = mainSpawn
	warn(player.Name .. ": all 8 islands are taken, spectating from the main island")
end

local function release(player)
	for id, p in pairs(owners) do
		if p == player then
			owners[id] = nil
			state[id].folder:SetAttribute("OwnerUserId", 0)
			state[id].folder:SetAttribute("OwnerName", "")
		end
	end
end

Players.PlayerAdded:Connect(assign)
Players.PlayerRemoving:Connect(release)
for _, p in ipairs(Players:GetPlayers()) do
	assign(p)
	if p.Character then
		p:LoadCharacter()
	end
end

_G.RTSIslandService = Service -- simple access for other server scripts until a module layout is chosen
