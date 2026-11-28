--[[
	NavGrid (ModuleScript -> ReplicatedStorage.RTSData)

	Troop pathfinding on the 1-stud cost grid exported from Blender.
	Roblox's PathfindingService works on ~4-stud voxels, too coarse for 1-stud soldiers on 7-stud streets,
	so troops use this grid: roads are cheapest, rubble is slow, buildings / wrecks / craters / water blocked.

	local NavGrid = require(ReplicatedStorage.RTSData.NavGrid)
	local path = NavGrid.FindPath(fromPosition, toPosition)   -- { Vector3, ... } or nil
	local cost = NavGrid.CostAt(position)                       -- 10..30 walkable, >= 254 blocked
]]

local HttpService = game:GetService("HttpService")
local raw = HttpService:JSONDecode(require(script.Parent:WaitForChild("NavGridData")))

local W, H = raw.width, raw.height
local OX, OY = raw.origin[1], raw.origin[2] -- Blender origin (x, y)
local GROUND_Y = 2.1
local cells = buffer.create(W * H)

for r, row in ipairs(raw.rows) do
	local c = 0
	for i = 1, #row, 2 do
		local v, n = row[i], row[i + 1]
		buffer.fill(cells, (r - 1) * W + c, v, n)
		c += n
	end
end
raw = nil

local NavGrid = { Width = W, Height = H }

-- Roblox (x, z) -> grid (col, row): Blender X = x, Blender Y = -z
local function toCell(pos)
	return math.floor(pos.X - OX), math.floor(-pos.Z - OY)
end
local function toWorld(col, row)
	return Vector3.new(OX + col + 0.5, GROUND_Y, -(OY + row + 0.5))
end
local function cost(col, row)
	if col < 0 or row < 0 or col >= W or row >= H then
		return 255
	end
	return buffer.readu8(cells, row * W + col)
end

function NavGrid.CostAt(pos)
	return cost(toCell(pos))
end

-- binary heap keyed by f-score
local function push(heap, node, f)
	heap.n += 1
	local i = heap.n
	heap.k[i], heap.f[i] = node, f
	while i > 1 do
		local p = i // 2
		if heap.f[p] <= heap.f[i] then
			break
		end
		heap.k[p], heap.k[i] = heap.k[i], heap.k[p]
		heap.f[p], heap.f[i] = heap.f[i], heap.f[p]
		i = p
	end
end
local function pop(heap)
	local top = heap.k[1]
	heap.k[1], heap.f[1] = heap.k[heap.n], heap.f[heap.n]
	heap.k[heap.n], heap.f[heap.n] = nil, nil
	heap.n -= 1
	local i = 1
	while true do
		local l, r, s = i * 2, i * 2 + 1, i
		if l <= heap.n and heap.f[l] < heap.f[s] then
			s = l
		end
		if r <= heap.n and heap.f[r] < heap.f[s] then
			s = r
		end
		if s == i then
			break
		end
		heap.k[s], heap.k[i] = heap.k[i], heap.k[s]
		heap.f[s], heap.f[i] = heap.f[i], heap.f[s]
		i = s
	end
	return top
end

local DIRS = { { 1, 0, 1 }, { -1, 0, 1 }, { 0, 1, 1 }, { 0, -1, 1 }, { 1, 1, 1.414 }, { 1, -1, 1.414 }, { -1, 1, 1.414 }, { -1, -1, 1.414 } }

-- A* with octile heuristic. maxNodes guards server time on very long or impossible requests.
function NavGrid.FindPath(fromPos, toPos, maxNodes)
	maxNodes = maxNodes or 60000
	local sc, sr = toCell(fromPos)
	local gc, gr = toCell(toPos)
	if cost(gc, gr) >= 254 or cost(sc, sr) >= 254 then
		return nil
	end
	local start, goal = sr * W + sc, gr * W + gc
	local g, came, closed = { [start] = 0 }, {}, {}
	local heap = { n = 0, k = {}, f = {} }
	push(heap, start, 0)
	local expanded = 0
	while heap.n > 0 do
		local cur = pop(heap)
		if cur == goal then
			local out, node = {}, goal
			while node do
				table.insert(out, 1, toWorld(node % W, node // W))
				node = came[node]
			end
			return out
		end
		if not closed[cur] then
			closed[cur] = true
			expanded += 1
			if expanded > maxNodes then
				return nil
			end
			local cc, cr = cur % W, cur // W
			for _, d in ipairs(DIRS) do
				local nc, nr = cc + d[1], cr + d[2]
				local c = cost(nc, nr)
				-- no diagonal corner-cutting past blocked cells
				if c < 254 and (d[3] == 1 or (cost(cc + d[1], cr) < 254 and cost(cc, cr + d[2]) < 254)) then
					local nid = nr * W + nc
					local ng = g[cur] + d[3] * c / 10
					if g[nid] == nil or ng < g[nid] then
						g[nid] = ng
						came[nid] = cur
						local dx, dy = math.abs(nc - gc), math.abs(nr - gr)
						push(heap, nid, ng + (dx + dy) + (1.414 - 2) * math.min(dx, dy))
					end
				end
			end
		end
	end
	return nil
end

return NavGrid
