--!strict
-- Pre-cloned instance pool, parked in a hidden folder under workspace.CurrentCamera (client only).
local Clean = require(script.Parent.Clean)

local PARK_CFRAME = CFrame.new(0, -10000, 0)

local Pool = {}
Pool.__index = Pool

export type Pool = typeof(setmetatable(
	{} :: { _template: Instance, _free: { Instance }, _all: { Instance } },
	Pool
))

local function getFolder(): Folder
	local cam = workspace.CurrentCamera
	if not cam then
		error("[CombatKitFx] Pool needs workspace.CurrentCamera (client only)")
	end
	local f = cam:FindFirstChild("CK_Pool")
	if f and f:IsA("Folder") then
		return f
	end
	local nf = Instance.new("Folder")
	nf.Name = "CK_Pool"
	nf.Parent = cam
	return nf
end

local function eachNode(inst: Instance, fn: (Instance) -> ())
	fn(inst)
	for _, d in inst:GetDescendants() do
		fn(d)
	end
end

local function stamp(inst: Instance)
	eachNode(inst, function(n)
		if n:IsA("BasePart") then
			n:SetAttribute("CK_T", n.Transparency)
			n:SetAttribute("CK_A", n.Anchored)
		end
	end)
end

local function park(inst: Instance)
	eachNode(inst, function(n)
		if n:IsA("ParticleEmitter") or n:IsA("Trail") or n:IsA("Beam") or n:IsA("Light") then
			(n :: any).Enabled = false
		elseif n:IsA("BasePart") then
			n.Anchored = true
			n:SetAttribute("CKFading", nil)
			n.AssemblyLinearVelocity = Vector3.zero
			n.AssemblyAngularVelocity = Vector3.zero
			n.Transparency = 1
		end
	end)
	if inst:IsA("Model") or inst:IsA("BasePart") then
		(inst :: any):PivotTo(PARK_CFRAME)
	end
end

local function unpark(inst: Instance)
	eachNode(inst, function(n)
		if n:IsA("BasePart") then
			local t = n:GetAttribute("CK_T")
			local a = n:GetAttribute("CK_A")
			n.Transparency = if typeof(t) == "number" then t else 0
			n.Anchored = if typeof(a) == "boolean" then a else true
			n:SetAttribute("CKFading", nil)
		end
	end)
end

function Pool.new(template: Instance, size: number): Pool
	local self = setmetatable({
		_template = template,
		_free = {},
		_all = {},
	}, Pool)
	for _ = 1, math.max(0, size) do
		self:_grow()
	end
	return self
end

function Pool._grow(self: Pool)
	local clone = self._template:Clone()
	stamp(clone)
	park(clone)
	clone.Parent = getFolder()
	table.insert(self._free, clone)
	table.insert(self._all, clone)
end

function Pool.take(self: Pool): Instance
	if #self._free == 0 then
		self:_grow()
	end
	local inst = table.remove(self._free) :: Instance
	unpark(inst)
	return inst
end

-- Resets CFrame, transparency, emitters off, then parks.
function Pool.give(self: Pool, inst: Instance)
	if table.find(self._free, inst) then
		return
	end
	Clean.untrack(inst)
	park(inst)
	inst.Parent = getFolder()
	table.insert(self._free, inst)
end

function Pool.destroy(self: Pool)
	for _, inst in self._all do
		pcall(inst.Destroy, inst)
	end
	table.clear(self._all)
	table.clear(self._free)
end

return Pool
