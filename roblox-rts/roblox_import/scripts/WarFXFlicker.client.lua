--[[
	WarFXFlicker (LocalScript -> StarterPlayer > StarterPlayerScripts)

	Makes every fire light flicker on the client (no network traffic).
	Only lights near the camera are updated, to keep it cheap.
]]

local RunService = game:GetService("RunService")
local CollectionService = game:GetService("CollectionService")

local UPDATE_RADIUS = 250
local lights = {}

local function track(light)
	lights[light] = math.random() * 100
end
for _, light in ipairs(CollectionService:GetTagged("WarFireLight")) do
	track(light)
end
CollectionService:GetInstanceAddedSignal("WarFireLight"):Connect(track)
CollectionService:GetInstanceRemovedSignal("WarFireLight"):Connect(function(light)
	lights[light] = nil
end)

RunService.RenderStepped:Connect(function()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local camPos = cam.CFrame.Position
	local t = os.clock()
	for light, seed in pairs(lights) do
		local parent = light.Parent
		if parent and parent:IsA("Attachment") and (parent.WorldPosition - camPos).Magnitude < UPDATE_RADIUS then
			local base = light:GetAttribute("BaseBrightness") or 2
			local n = math.noise(t * 6, seed) * 0.5 + math.noise(t * 17, seed + 3) * 0.25
			light.Brightness = base * (0.85 + n)
		end
	end
end)
