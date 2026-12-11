--!strict
-- StudioCritics: Play-mode critics for roblox-combat-kit. Run via Studio MCP run_code in Play.
-- Usage: local C = require(path); C.configure{...}; C.start(); ...play the cue...; C.report(thresholds)

local RunService = game:GetService("RunService")
local CollectionService = game:GetService("CollectionService")
local Workspace = game:GetService("Workspace")

local M = {}

local cfg = {
	roots = {} :: { Instance }, -- empty -> workspace + CurrentCamera
	tag = "CKFx",
	prefix = "CK_",
	sampleHz = 30,
}

local state = {
	conns = {} :: { RBXScriptConnection },
	peak = { parts = 0, emitters = 0, particles = 0 },
	bursts = 0,
	t0 = 0,
	added = {} :: { { t: number, part: BasePart, size: Vector3 } },
	damage = {} :: { { t: number, target: string, amount: number, attacker: string?, charge: number? } },
	humanoids = {} :: { [Humanoid]: number },
	lastDuration = 0,
	lastLeftovers = nil :: number?,
	lastBig = nil :: { any }?,
	lastOpacity = nil :: number?,
}

function M.configure(opts: { roots: { Instance }?, tag: string?, prefix: string?, sampleHz: number? })
	if opts.roots then cfg.roots = opts.roots end
	if opts.tag then cfg.tag = opts.tag end
	if opts.prefix then cfg.prefix = opts.prefix end
	if opts.sampleHz then cfg.sampleHz = opts.sampleHz end
end

local function roots(): { Instance }
	if #cfg.roots > 0 then return cfg.roots end
	local r: { Instance } = { Workspace }
	if Workspace.CurrentCamera then table.insert(r, Workspace.CurrentCamera) end
	return r
end

local function isFxName(inst: Instance): boolean
	return string.sub(inst.Name, 1, #cfg.prefix) == cfg.prefix or CollectionService:HasTag(inst, cfg.tag)
end

-- instance is under an effect folder/model, or is itself tagged/prefixed
local function isFx(inst: Instance): boolean
	local cur: Instance? = inst
	while cur and cur ~= game do
		if isFxName(cur) then return true end
		cur = cur.Parent
	end
	return false
end

-- all fx instances currently alive under the roots (descendants of tagged/prefixed nodes)
local function liveFx(): { Instance }
	local out, seen = {}, {}
	for _, root in roots() do
		for _, d in root:GetDescendants() do
			if not seen[d] and isFx(d) then
				seen[d] = true
				table.insert(out, d)
			end
		end
	end
	return out
end

local function emitterLive(e: ParticleEmitter): boolean
	return e.Enabled or e:GetAttribute("CKBurst") ~= nil
end

local function snapshot()
	local parts, emitters, particles = 0, 0, 0
	for _, d in liveFx() do
		if d:IsA("BasePart") then
			parts += 1
		elseif d:IsA("ParticleEmitter") then
			emitters += 1
			if d.Enabled then
				particles += d.Rate * d.Lifetime.Max
			end
		end
	end
	particles += state.bursts
	state.peak.parts = math.max(state.peak.parts, parts)
	state.peak.emitters = math.max(state.peak.emitters, emitters)
	state.peak.particles = math.max(state.peak.particles, math.floor(particles))
end

-- Burst estimate: hooks ParticleEmitter:Emit via attribute-free approach: count emitters that
-- carry attribute "EmitCount" (Roblox standard) once when they appear, each counted for Lifetime.Max.
local function watchBurst(inst: Instance)
	if inst:IsA("ParticleEmitter") and isFx(inst) then
		local n = inst:GetAttribute("EmitCount")
		if type(n) == "number" then
			state.bursts += n
			task.delay(inst.Lifetime.Max, function() state.bursts = math.max(0, state.bursts - n) end)
		end
	end
end

-- Start recording (call right before the cue fires). Safe to call again to reset.
function M.start()
	for _, c in state.conns do c:Disconnect() end
	state.conns = {}
	state.peak = { parts = 0, emitters = 0, particles = 0 }
	state.bursts = 0
	state.added = {}
	state.damage = {}
	state.t0 = os.clock()
	for _, root in roots() do
		table.insert(state.conns, root.DescendantAdded:Connect(function(d)
			watchBurst(d)
			if d:IsA("BasePart") and isFx(d) then
				table.insert(state.added, { t = os.clock() - state.t0, part = d, size = d.Size })
			end
		end))
	end
	local acc = 0
	table.insert(state.conns, RunService.Heartbeat:Connect(function(dt)
		acc += dt
		if acc >= 1 / cfg.sampleHz then
			acc = 0
			snapshot()
		end
	end))
	M.damageLog()
end

function M.stop()
	for _, c in state.conns do c:Disconnect() end
	state.conns = {}
end

-- Samples for durationSec (yields), returns peak counts. Calls start() if not started.
function M.vfxBudget(durationSec: number)
	if #state.conns == 0 then M.start() end
	local t = os.clock()
	while os.clock() - t < durationSec do
		task.wait(1 / cfg.sampleHz)
	end
	snapshot()
	state.lastDuration = durationSec
	return { parts = state.peak.parts, emitters = state.peak.emitters, particles = state.peak.particles }
end

-- Effect instances still alive afterSec seconds after start(). Yields for the remaining time.
function M.leftovers(afterSec: number?)
	local after = afterSec or 10
	local remaining = after - (os.clock() - state.t0)
	if remaining > 0 then task.wait(remaining) end
	local list = {}
	for _, d in liveFx() do
		if d:IsA("BasePart") or d:IsA("ParticleEmitter") or d:IsA("Light") or d:IsA("Trail") or d:IsA("Beam") then
			table.insert(list, d:GetFullName())
		end
	end
	state.lastLeftovers = #list
	return { count = #list, names = list }
end

-- Parts larger than maxSize (any axis) added within `window` s of cueTime (seconds since start()).
function M.bigParts(cueTime: number?, window: number?, maxSize: number?)
	local c, w, m = cueTime or 0, window or 4, maxSize or 6
	local list = {}
	for _, a in state.added do
		if a.t >= c and a.t <= c + w then
			local s = a.size
			if math.max(s.X, s.Y, s.Z) > m then
				table.insert(list, { name = a.part:GetFullName(), t = a.t, size = { s.X, s.Y, s.Z } })
			end
		end
	end
	state.lastBig = list
	return list
end

-- Attacker + charge come from attributes the server move code sets on the VICTIM Humanoid before applying damage
-- (the model is checked as a fallback): CKLastAttacker (string name or number UserId) and CKCharge (number 0-1).
local function readAttrs(h: Humanoid): (string?, number?)
	local a: any = h:GetAttribute("CKLastAttacker")
	local c: any = h:GetAttribute("CKCharge")
	local model = h.Parent
	if a == nil and model then a = model:GetAttribute("CKLastAttacker") end
	if c == nil and model then c = model:GetAttribute("CKCharge") end
	return if a ~= nil then tostring(a) else nil, if type(c) == "number" then c else nil
end

-- Hook HealthChanged on every humanoid (and later ones). Log is {t, target, amount, attacker, charge}; damage positive.
function M.damageLog()
	local function hook(h: Humanoid)
		if state.humanoids[h] ~= nil then return end
		state.humanoids[h] = h.Health
		table.insert(state.conns, h.HealthChanged:Connect(function(new)
			local old = state.humanoids[h] or new
			state.humanoids[h] = new
			if new ~= old then
				local attacker, charge = readAttrs(h)
				table.insert(state.damage, {
					t = os.clock() - state.t0, target = h:GetFullName(), amount = old - new, attacker = attacker, charge = charge,
				})
			end
		end))
	end
	for _, d in Workspace:GetDescendants() do
		if d:IsA("Humanoid") then hook(d) end
	end
	table.insert(state.conns, Workspace.DescendantAdded:Connect(function(d)
		if d:IsA("Humanoid") then hook(d) end
	end))
	return state.damage
end

-- styleTokens: { core = { maxTransparency = number } } (default 0.1). Counts fx BaseParts that are
-- tagged style "core" (attribute CKStyle == "core") and whose Transparency > maxTransparency.
function M.opacity(styleTokens: { [string]: any }?)
	local tokens = styleTokens or {}
	local core = tokens.core or {}
	local maxT: number = core.maxTransparency or 0.1
	local bad = {}
	for _, d in liveFx() do
		-- Fully invisible parts (Transparency >= 0.999: hidden before a delayed fade, or done fading) are not a look violation.
		if d:IsA("BasePart") and d:GetAttribute("CKStyle") == "core" and d:GetAttribute("CKFading") ~= true and d.Transparency > maxT + 1e-4 and d.Transparency < 0.999 then -- epsilon: float32 0.1 > 0.1
			table.insert(bad, d:GetFullName())
		end
	end
	state.lastOpacity = #bad
	return { count = #bad, names = bad }
end

-- thresholds: table matching critics/thresholds.json. opts: { cueTime, styleTokens }
-- Returns a JSON-able table; call after vfxBudget/leftovers so values exist.
function M.report(thresholds: { [string]: any }, opts: { cueTime: number?, styleTokens: { [string]: any }? }?)
	local o = opts or {}
	local big = thresholds.big_parts or { count = 0, size = 6, window = 4 }
	local bigList = M.bigParts(o.cueTime or 0, big.window, big.size)
	local tokens = o.styleTokens
	if not tokens and thresholds.core_max_transparency then
		tokens = { core = { maxTransparency = thresholds.core_max_transparency } }
	end
	local op = M.opacity(tokens)
	local res = {
		peak_parts = { value = state.peak.parts, threshold = thresholds.peak_parts, pass = state.peak.parts <= thresholds.peak_parts },
		peak_emitters = { value = state.peak.emitters, threshold = thresholds.peak_emitters, pass = state.peak.emitters <= thresholds.peak_emitters },
		peak_particles = { value = state.peak.particles, threshold = thresholds.peak_particles, pass = state.peak.particles <= thresholds.peak_particles },
		big_parts = { value = #bigList, threshold = big.count, pass = #bigList <= big.count, detail = bigList },
		opacity_violations = { value = op.count, threshold = thresholds.opacity_violations, pass = op.count <= thresholds.opacity_violations, detail = op.names },
		damage = state.damage,
	}
	if state.lastLeftovers ~= nil then
		res.leftovers_10s = { value = state.lastLeftovers, threshold = thresholds.leftovers_10s, pass = state.lastLeftovers <= thresholds.leftovers_10s }
	end
	return res
end

return M
