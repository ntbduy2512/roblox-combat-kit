--!strict
-- Effect lifetime tracking and cleanup scopes.

export type Item = Instance | RBXScriptConnection | (() -> ())

export type Scope = {
	add: (self: Scope, item: any) -> any,
	done: (self: Scope) -> (),
	isDone: (self: Scope) -> boolean,
}

type Entry = {
	release: ((Instance) -> ())?,
	conn: RBXScriptConnection?,
}

local DEFAULT_LIFETIME = 20

local Clean = {}

local tracked: { [Instance]: Entry } = {}
local liveCount = 0

local function untrack(inst: Instance)
	local entry = tracked[inst]
	if not entry then
		return
	end
	tracked[inst] = nil
	liveCount -= 1
	if entry.conn then
		entry.conn:Disconnect()
		entry.conn = nil
	end
end

-- Registers an instance. At maxLifetime it is force-destroyed, or handed to `release` (e.g. pool give).
-- Already-tracked instances keep their first lifetime.
function Clean.track(inst: Instance, maxLifetime: number?, release: ((Instance) -> ())?): Instance
	if tracked[inst] then
		return inst
	end
	local entry: Entry = { release = release, conn = nil }
	tracked[inst] = entry
	liveCount += 1
	entry.conn = inst.Destroying:Once(function()
		untrack(inst)
	end)
	task.delay(maxLifetime or DEFAULT_LIFETIME, function()
		if tracked[inst] == entry then
			Clean.force(inst)
		end
	end)
	return inst
end

function Clean.untrack(inst: Instance)
	untrack(inst)
end

function Clean.isTracked(inst: Instance): boolean
	return tracked[inst] ~= nil
end

-- Immediate cleanup of one tracked instance (release callback if given, else Destroy).
function Clean.force(inst: Instance)
	local entry = tracked[inst]
	untrack(inst)
	if entry and entry.release then
		pcall(entry.release, inst)
	else
		pcall(inst.Destroy, inst)
	end
end

function Clean.count(): number
	return liveCount
end

local function dispose(item: any)
	local kind = typeof(item)
	if kind == "Instance" then
		if tracked[item] then
			Clean.force(item)
		else
			pcall(item.Destroy, item)
		end
	elseif kind == "RBXScriptConnection" then
		item:Disconnect()
	elseif kind == "function" then
		local ok, err = pcall(item)
		if not ok then
			warn("[CombatKitFx] cleanup fn failed: " .. tostring(err))
		end
	end
end

local ScopeMT = {}
ScopeMT.__index = ScopeMT

function ScopeMT.add(self: any, item: any): any
	if self._done then
		dispose(item)
		return item
	end
	table.insert(self._items, item)
	if typeof(item) == "Instance" then
		Clean.track(item, DEFAULT_LIFETIME)
	end
	return item
end

function ScopeMT.done(self: any)
	if self._done then
		return
	end
	self._done = true
	local items = self._items
	self._items = {}
	for i = #items, 1, -1 do
		dispose(items[i])
	end
end

function ScopeMT.isDone(self: any): boolean
	return self._done
end

function Clean.scope(): Scope
	return setmetatable({ _items = {}, _done = false }, ScopeMT) :: any
end

return Clean
