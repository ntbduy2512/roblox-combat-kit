--!strict
-- Small effect building blocks. All take a Clean scope first.
-- Timing rule: every effect fades in over 1-3 frames and out over 4-12 frames; only flash may appear in one frame.
local CollectionService = game:GetService("CollectionService")
local TweenService = game:GetService("TweenService")

local Clean = require(script.Parent.Clean)

type Scope = Clean.Scope

export type Token = {
	color: Color3,
	transparency: number,
	material: Enum.Material,
	light: (boolean | number)?, -- true = PointLight at brightness 1.5; a number sets the brightness
	lightRange: number?, -- PointLight range, default 10
}

export type Style = {
	core: Token,
	edge: Token,
	glow: Token,
}

local FADE_IN = 0.04 -- ~2-3 frames
local FADE_OUT_MIN = 0.07 -- ~4 frames
local FADE_OUT_MAX = 0.2 -- ~12 frames

local Fx = {}

local style: Style = {
	core = { color = Color3.fromRGB(235, 235, 245), transparency = 0.1, material = Enum.Material.SmoothPlastic },
	edge = { color = Color3.fromRGB(255, 255, 255), transparency = 0.1, material = Enum.Material.Neon },
	glow = { color = Color3.fromRGB(200, 220, 255), transparency = 0.4, material = Enum.Material.Neon, light = true },
}

local assets: Instance? = nil
local rule = { enforce = true, coreMaxTransparency = 0.1 }
local liveFolder: Folder? = nil

-- Config -----------------------------------------------------------------

function Fx.setStyle(tokens: Style)
	assert(tokens and tokens.core and tokens.edge and tokens.glow, "Fx.setStyle needs {core, edge, glow}")
	style = tokens
end

function Fx.getStyle(): Style
	return style
end

-- Folder holding MeshParts: Ring, Ring_Edge, Shard, Shard_Edge, Spike, Crystal, Column, Orb, Crescent (+ _Edge).
function Fx.setAssets(folder: Instance?)
	assets = folder
end

-- Opacity rule: core transparency <= coreMaxTransparency (0.1) for elemental palettes.
function Fx.configure(opts: { enforce: boolean?, coreMaxTransparency: number? })
	if opts.enforce ~= nil then
		rule.enforce = opts.enforce
	end
	if opts.coreMaxTransparency then
		rule.coreMaxTransparency = opts.coreMaxTransparency
	end
end

-- Helpers ----------------------------------------------------------------

local function getLive(): Folder
	if liveFolder and liveFolder.Parent then
		return liveFolder
	end
	local f = workspace:FindFirstChild("CK_FxLive")
	if not (f and f:IsA("Folder")) then
		f = Instance.new("Folder")
		f.Name = "CK_FxLive"
		f.Parent = workspace
	end
	liveFolder = f :: Folder
	return liveFolder :: Folder
end

-- Every live instance Fx creates is tagged CKFx and carries CKStyle = "core" | "edge" | "glow" (read by StudioCritics).
local function mark(inst: Instance, kind: string)
	CollectionService:AddTag(inst, "CKFx")
	inst:SetAttribute("CKStyle", kind)
end

local function coreTransparency(t: number): number
	if rule.enforce then
		return math.min(t, rule.coreMaxTransparency)
	end
	return t
end

local function tween(scope: Scope, inst: Instance, time: number, props: { [string]: any }, es: Enum.EasingStyle?, delay: number?)
	local tw = TweenService:Create(
		inst,
		TweenInfo.new(time, es or Enum.EasingStyle.Quad, Enum.EasingDirection.Out, 0, false, delay or 0),
		props
	)
	scope:add(function()
		tw:Cancel()
		tw:Destroy()
	end)
	-- CKFading: StudioCritics.opacity skips parts while a Transparency tween runs on them.
	local fades = props.Transparency ~= nil and inst:IsA("BasePart")
	if fades then
		tw.Completed:Once(function()
			inst:SetAttribute("CKFading", nil)
		end)
		if (delay or 0) > 0 then
			task.delay(delay :: number, function()
				if tw.PlaybackState == Enum.PlaybackState.Playing then
					inst:SetAttribute("CKFading", true)
				end
			end)
		else
			inst:SetAttribute("CKFading", true)
		end
	end
	tw:Play()
	return tw
end

-- Fade-in over ~2 frames, fade-out over 4-12 frames at the end of `total`.
local function fadeParts(scope: Scope, parts: { BasePart }, total: number, base: { [BasePart]: number })
	local outDur = math.clamp(total * 0.4, FADE_OUT_MIN, FADE_OUT_MAX)
	outDur = math.min(outDur, math.max(FADE_OUT_MIN, total - FADE_IN))
	local outDelay = math.max(FADE_IN, total - outDur)
	for _, p in parts do
		local b = base[p]
		p.Transparency = 1
		tween(scope, p, FADE_IN, { Transparency = b }, Enum.EasingStyle.Linear)
		tween(scope, p, outDur, { Transparency = 1 }, Enum.EasingStyle.Linear, outDelay)
	end
end

local function retire(scope: Scope, inst: Instance, after: number)
	Clean.track(inst, after + 0.5)
	scope:add(inst)
	task.delay(after, function()
		if inst.Parent then
			Clean.force(inst)
		end
	end)
end

local function capital(s: string): string
	return s:sub(1, 1):upper() .. s:sub(2)
end

-- Shape building (mesh from assets folder, primitive fallback) --------------------

type Built = {
	core: BasePart,
	edge: BasePart?,
	parts: { BasePart },
	isMesh: boolean,
	native: Vector3,
	rot: CFrame,
}

local FALLBACK: { [string]: { size: Vector3, shape: Enum.PartType, rot: CFrame } } = {
	ring = { size = Vector3.new(0.2, 2, 2), shape = Enum.PartType.Cylinder, rot = CFrame.Angles(0, 0, math.pi / 2) },
	orb = { size = Vector3.new(1, 1, 1), shape = Enum.PartType.Ball, rot = CFrame.identity },
	shard = { size = Vector3.new(0.3, 2, 0.6), shape = Enum.PartType.Block, rot = CFrame.identity },
	spike = { size = Vector3.new(0.4, 2, 0.4), shape = Enum.PartType.Block, rot = CFrame.identity },
	crystal = { size = Vector3.new(0.6, 2, 0.6), shape = Enum.PartType.Block, rot = CFrame.identity },
	column = { size = Vector3.new(4, 1, 1), shape = Enum.PartType.Cylinder, rot = CFrame.Angles(0, 0, math.pi / 2) },
	crescent = { size = Vector3.new(2, 0.3, 2), shape = Enum.PartType.Block, rot = CFrame.identity },
}

local function prep(p: BasePart)
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Massless = true
end

local function build(shape: string): Built
	local name = capital(shape)
	local folder = assets
	local src = folder and folder:FindFirstChild(name)
	if src and src:IsA("MeshPart") then
		local core = src:Clone()
		prep(core)
		local parts: { BasePart } = { core }
		local edge: BasePart? = nil
		local esrc = folder and folder:FindFirstChild(name .. "_Edge")
		if esrc and esrc:IsA("MeshPart") then
			local e = esrc:Clone()
			prep(e)
			edge = e
			table.insert(parts, e)
		end
		return { core = core, edge = edge, parts = parts, isMesh = true, native = core.Size, rot = CFrame.identity }
	end
	local fb = FALLBACK[shape] or FALLBACK.orb
	local p = Instance.new("Part")
	p.Name = name
	p.Shape = fb.shape
	p.Size = fb.size
	prep(p)
	return { core = p, edge = nil, parts = { p }, isMesh = false, native = fb.size, rot = fb.rot }
end

local function place(b: Built, cf: CFrame)
	for _, p in b.parts do
		p.CFrame = cf * b.rot
	end
end

local function dressBuilt(b: Built, tokens: Style)
	for _, p in b.parts do
		Fx.dress(nil, p, tokens)
	end
end

local function baseOf(b: Built): { [BasePart]: number }
	local m = {}
	for _, p in b.parts do
		m[p] = p.Transparency
	end
	return m
end

-- Public -----------------------------------------------------------------

-- Apply material, colour, transparency, light from style tokens. Edge: parts named *_Edge; glow: *Glow*; else core.
function Fx.dress(scope: Scope?, target: Instance, tokens: Style?): Instance
	local st = tokens or style
	local function one(p: BasePart)
		local kind = "core"
		if p.Name:sub(-5) == "_Edge" or p.Name == "Edge" then
			kind = "edge"
		elseif p.Name:find("Glow") then
			kind = "glow"
		end
		local tk: Token = (st :: any)[kind]
		mark(p, kind)
		p.Color = tk.color
		p.Material = tk.material
		p.Transparency = if kind == "core" then coreTransparency(tk.transparency) else tk.transparency
		p.CastShadow = false
		local lightVal: any = tk.light
		if lightVal and lightVal ~= 0 then
			local l = p:FindFirstChildOfClass("PointLight") or Instance.new("PointLight")
			l.Color = tk.color
			l.Range = tk.lightRange or 10
			l.Brightness = if type(lightVal) == "number" then lightVal else 1.5
			l.Shadows = false
			l.Parent = p
		end
	end
	if target:IsA("BasePart") then
		one(target)
	end
	for _, d in target:GetDescendants() do
		if d:IsA("BasePart") then
			one(d)
		end
	end
	if scope then
		scope:add(target)
	end
	return target
end

-- Stop emitters/trails/beams, fade parts, then destroy.
function Fx.stop(scope: Scope, target: Instance, fade: number?)
	local f = fade or 0.15
	local wait = f
	local function handle(n: Instance)
		if n:IsA("ParticleEmitter") then
			n.Enabled = false
			wait = math.max(wait, f + n.Lifetime.Max)
		elseif n:IsA("Trail") then
			n.Enabled = false
			wait = math.max(wait, f + n.Lifetime)
		elseif n:IsA("Beam") or n:IsA("Light") then
			(n :: any).Enabled = false
		elseif n:IsA("BasePart") then
			tween(scope, n, f, { Transparency = 1 }, Enum.EasingStyle.Linear)
		end
	end
	handle(target)
	for _, d in target:GetDescendants() do
		handle(d)
	end
	Clean.track(target, wait + 0.5)
	task.delay(wait, function()
		if target.Parent then
			Clean.force(target)
		end
	end)
end

local ringUsed: { [any]: boolean } = setmetatable({}, { __mode = "k" }) :: any

export type RingOpts = {
	r0: number?,
	r1: number?,
	time: number?,
	height: number?,
	transparency: number?,
	style: Style?,
}

-- Ground shockwave. One ring per cue (scope): a second call on the same scope is ignored.
-- Thin bar, start transparency ~0.55 (the ring deliberately bypasses the core opacity rule).
function Fx.ring(scope: Scope, cf: CFrame, opts: RingOpts?): BasePart?
	local o = opts or {}
	if ringUsed[scope] then
		return nil
	end
	ringUsed[scope] = true
	local r0, r1 = o.r0 or 1, o.r1 or 10
	local time = o.time or 0.35
	local height = o.height or 0.15
	local b = build("ring")
	dressBuilt(b, o.style or style)
	local startT = o.transparency or 0.55
	for _, p in b.parts do
		p.Transparency = startT
		p:SetAttribute("CKStyle", "glow") -- translucent by design: exempt from the core opacity limit
	end
	local nr = if b.isMesh then math.max(b.native.X, b.native.Z) / 2 else b.native.Y / 2
	local function sizeAt(r: number): Vector3
		if b.isMesh then
			local k = r / nr
			return Vector3.new(b.native.X * k, height, b.native.Z * k)
		end
		return Vector3.new(height, 2 * r, 2 * r)
	end
	place(b, cf)
	for _, p in b.parts do
		p.Size = sizeAt(r0)
		p.Parent = getLive()
		retire(scope, p, time + 0.1)
		tween(scope, p, time, { Size = sizeAt(r1) })
	end
	fadeParts(scope, b.parts, time, baseOf(b))
	return b.core
end

export type PopOpts = { s0: number?, s1: number?, time: number?, shape: string?, style: Style? }

-- Short scale-up + fade burst.
function Fx.pop(scope: Scope, cf: CFrame, opts: PopOpts?): BasePart
	local o = opts or {}
	local s0, s1 = o.s0 or 1, o.s1 or 4
	local time = o.time or 0.22
	local b = build(o.shape or "orb")
	dressBuilt(b, o.style or style)
	local nd = math.max(b.native.X, b.native.Y, b.native.Z)
	place(b, cf)
	for _, p in b.parts do
		p.Size = b.native * (s0 / nd)
		p.Parent = getLive()
		retire(scope, p, time + 0.1)
		tween(scope, p, time, { Size = b.native * (s1 / nd) })
	end
	fadeParts(scope, b.parts, time, baseOf(b))
	return b.core
end

export type ShatterOpts = {
	count: number?,
	life: number?,
	speed: number?,
	size: number?,
	dir: Vector3?, -- world direction to throw shards; nil = up and outward from cf
	spread: number?, -- 0 = tight along dir, 1 = wide cone (default 0.5 with dir)
	style: Style?,
}

-- Shard meshes thrown with gravity; fade and clean by opts.life.
function Fx.shatter(scope: Scope, cf: CFrame, opts: ShatterOpts?)
	local o = opts or {}
	local count = math.clamp(o.count or 8, 1, 24)
	local life = o.life or 1.0
	local speed = o.speed or 28
	local size = o.size or 1
	local st = o.style or style
	for _ = 1, count do
		local b = build("shard")
		dressBuilt(b, st)
		local nd = math.max(b.native.X, b.native.Y, b.native.Z)
		local k = size * (0.6 + math.random() * 0.8) / nd
		local dir: Vector3
		if o.dir and o.dir.Magnitude > 1e-3 then
			local spread = math.clamp(o.spread or 0.5, 0, 1)
			local jitter = Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * 2 * spread
			dir = (o.dir.Unit + jitter + Vector3.new(0, 0.15, 0)).Unit -- slight lift so shards arc
		else
			dir = (cf.UpVector * 0.7 + Vector3.new(math.random() - 0.5, 0, math.random() - 0.5) * 2).Unit
		end
		local rotCf = CFrame.Angles(math.random() * 6.28, math.random() * 6.28, math.random() * 6.28)
		for i, p in b.parts do
			p.Size = b.native * k
			p.Anchored = false
			p.CFrame = cf * rotCf * b.rot
			p.Parent = getLive()
			p.AssemblyLinearVelocity = dir * speed * (0.5 + math.random() * 0.5)
			p.AssemblyAngularVelocity = Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * 20
			if i > 1 then
				local w = Instance.new("WeldConstraint")
				w.Part0 = b.core
				w.Part1 = p
				w.Parent = p
			end
			retire(scope, p, life)
		end
		fadeParts(scope, b.parts, life, baseOf(b))
	end
end

export type FlashOpts = { size: number?, time: number?, brightness: number?, range: number?, texture: string?, style: Style? }

-- Soft light + billboard flash. Never an opaque ball: billboard transparency starts at >= 0.55.
-- May appear in a single frame; default duration 0.06 s.
function Fx.flash(scope: Scope, cf: CFrame, opts: FlashOpts?): BasePart
	local o = opts or {}
	local time = o.time or 0.06
	local size = o.size or 6
	local st = o.style or style
	local color = st.glow.color

	local anchor = Instance.new("Part")
	anchor.Name = "CK_Flash"
	mark(anchor, "glow")
	anchor.Anchored = true
	anchor.CanCollide = false
	anchor.CanQuery = false
	anchor.CanTouch = false
	anchor.Transparency = 1
	anchor.Size = Vector3.new(0.2, 0.2, 0.2)
	anchor.CFrame = cf

	local light = Instance.new("PointLight")
	light.Color = color
	light.Range = o.range or 16
	light.Brightness = o.brightness or 3
	light.Shadows = false
	light.Parent = anchor

	local gui = Instance.new("BillboardGui")
	gui.Size = UDim2.fromScale(size * 0.6, size * 0.6)
	gui.AlwaysOnTop = false
	gui.LightInfluence = 0
	gui.Adornee = anchor
	gui.Parent = anchor

	local startT = math.max(0.55, st.glow.transparency)
	local face: GuiObject
	if o.texture then
		local img = Instance.new("ImageLabel")
		img.Image = o.texture
		img.BackgroundTransparency = 1
		img.ImageColor3 = color
		img.ImageTransparency = startT
		face = img
	else
		local fr = Instance.new("Frame")
		fr.BackgroundColor3 = color
		fr.BackgroundTransparency = startT
		fr.BorderSizePixel = 0
		local corner = Instance.new("UICorner")
		corner.CornerRadius = UDim.new(1, 0)
		corner.Parent = fr
		face = fr
	end
	face.AnchorPoint = Vector2.new(0.5, 0.5)
	face.Position = UDim2.fromScale(0.5, 0.5)
	face.Size = UDim2.fromScale(1, 1)
	face.Parent = gui

	anchor.Parent = getLive()
	retire(scope, anchor, time + 0.05)
	tween(scope, gui, time, { Size = UDim2.fromScale(size, size) })
	tween(scope, light, time, { Brightness = 0 }, Enum.EasingStyle.Linear)
	if face:IsA("ImageLabel") then
		tween(scope, face, time, { ImageTransparency = 1 }, Enum.EasingStyle.Linear)
	else
		tween(scope, face, time, { BackgroundTransparency = 1 }, Enum.EasingStyle.Linear)
	end
	return anchor
end

export type TrailOpts = { speed: number?, lifetime: number?, maxLen: number?, width: number?, style: Style? }

-- Trail between two attachments. Rule: lifetime * speed <= maxLen (default 8 studs); lifetime is clamped.
function Fx.trail(scope: Scope, a0: Attachment, a1: Attachment, opts: TrailOpts?): Trail
	local o = opts or {}
	local speed = math.max(o.speed or 30, 0.01)
	local maxLen = o.maxLen or 8
	local lifetime = math.min(o.lifetime or 0.2, maxLen / speed)
	local st = o.style or style

	local tr = Instance.new("Trail")
	tr.Name = "CK_Trail"
	mark(tr, "glow")
	tr.Attachment0 = a0
	tr.Attachment1 = a1
	tr.Lifetime = lifetime
	tr.MinLength = 0.1
	tr.FaceCamera = true
	tr.LightEmission = 1
	tr.Color = ColorSequence.new(st.glow.color, st.edge.color)
	-- head fades in over the first 5% of the length, tail fades out over the last 40%
	tr.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.05, st.glow.transparency),
		NumberSequenceKeypoint.new(0.6, math.min(1, st.glow.transparency + 0.2)),
		NumberSequenceKeypoint.new(1, 1),
	})
	tr.WidthScale = NumberSequence.new(o.width or 1, 0)
	tr.Parent = a0.Parent
	scope:add(tr)
	return tr
end

return Fx
