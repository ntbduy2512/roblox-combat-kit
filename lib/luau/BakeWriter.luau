--!strict
-- BakeWriter: stage baked KeyframeSequences in ServerStorage.__CombatKitStaging, then move them into the
-- game's animation folder in ONE undo step. Run from Studio MCP run_code in Edit mode.
--   local path = BakeWriter.begin(moveId, animId, meta)
--   BakeWriter.append(path, keyframes)          -- repeat; nothing visible changes
--   BakeWriter.commit(path, targetFolder)       -- one ChangeHistory recording

local ChangeHistoryService = game:GetService("ChangeHistoryService")
local HttpService = game:GetService("HttpService")
local ServerStorage = game:GetService("ServerStorage")

local STAGING = "__CombatKitStaging"
local META_ATTR = "CK_Meta"

export type Marker = { name: string, time: number }
export type Meta = {
	rig: string?,
	fps: number?,
	rootPart: string, -- Part0 of the root joint, e.g. HumanoidRootPart
	joints: { { string } }, -- { part, parent } per joint, parents first; joint 1 is the root joint
	markers: { Marker }?,
	loop: boolean?,
	priority: string?,
}
-- t seconds; p = root joint translation {x, y, z}; q = {qx, qy, qz, qw} per joint in meta.joints order.
export type KeyframeData = { t: number, p: { number }?, q: { number } }
export type Summary = { keyframes: number, markers: number, durationSec: number, path: string }

local BakeWriter = {}

local function stagingFolder(create: boolean): Folder?
	local f = ServerStorage:FindFirstChild(STAGING)
	if f and f:IsA("Folder") then
		return f
	end
	if create then
		local nf = Instance.new("Folder")
		nf.Name = STAGING
		nf.Parent = ServerStorage
		return nf
	end
	return nil
end

local function getSequence(path: string): KeyframeSequence
	local folder = stagingFolder(false)
	local seq = if folder then folder:FindFirstChild(path) else nil
	assert(seq and seq:IsA("KeyframeSequence"), "BakeWriter: no staged sequence " .. path)
	return seq
end

local function readMeta(seq: KeyframeSequence): Meta
	local raw = seq:GetAttribute(META_ATTR)
	assert(typeof(raw) == "string", "BakeWriter: staged sequence has no meta")
	return HttpService:JSONDecode(raw) :: Meta
end

local function resolveFolder(target: Instance | string): Instance
	if typeof(target) == "Instance" then
		return target :: Instance
	end
	local cur: Instance = game
	for i, node in string.split(target :: string, ".") do
		if i == 1 then
			cur = game:GetService(node)
		else
			local child: Instance? = cur:FindFirstChild(node)
			if not child then
				local folder = Instance.new("Folder")
				folder.Name = node
				folder.Parent = cur
				child = folder
			end
			cur = child :: Instance
		end
	end
	return cur
end

-- Starts a staged KeyframeSequence named "<moveId>_<animId>" (replaces a staged one). Returns its path key.
function BakeWriter.begin(moveId: string, animId: string, meta: Meta): string
	local folder = stagingFolder(true) :: Folder
	local path = moveId .. "_" .. animId
	local old = folder:FindFirstChild(path)
	if old then
		old:Destroy()
	end
	local seq = Instance.new("KeyframeSequence")
	seq.Name = path
	seq.Loop = meta.loop == true
	seq.Priority = (Enum.AnimationPriority :: any)[meta.priority or "Action"]
	seq:SetAttribute(META_ATTR, HttpService:JSONEncode(meta))
	seq.Parent = folder
	return path
end

-- Adds Keyframe + Pose trees to the staged sequence. Returns the keyframe count so far.
function BakeWriter.append(path: string, keyframes: { KeyframeData }): number
	local seq = getSequence(path)
	local meta = readMeta(seq)
	for _, k in keyframes do
		local kf = Instance.new("Keyframe")
		kf.Time = k.t
		local rootPose = Instance.new("Pose")
		rootPose.Name = meta.rootPart
		rootPose.Weight = 0
		rootPose.Parent = kf
		local poses: { [string]: Pose } = { [meta.rootPart] = rootPose }
		for i, j in meta.joints do
			local o = (i - 1) * 4
			local qx, qy, qz, qw = k.q[o + 1], k.q[o + 2], k.q[o + 3], k.q[o + 4]
			local mag = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
			if mag < 1e-6 then
				qx, qy, qz, qw, mag = 0, 0, 0, 1, 1
			end
			local p = if i == 1 and k.p then k.p else { 0, 0, 0 }
			local pose = Instance.new("Pose")
			pose.Name = j[1]
			pose.Weight = 1
			pose.CFrame = CFrame.new(p[1], p[2], p[3], qx / mag, qy / mag, qz / mag, qw / mag)
			local parent = poses[j[2]]
			assert(parent, "BakeWriter: parent pose missing for " .. j[1])
			pose.Parent = parent
			poses[j[1]] = pose
		end
		kf.Parent = seq
	end
	return #seq:GetKeyframes()
end

-- Adds markers, replaces any same-named sequence in targetFolder (Instance or dotted path from a service,
-- created if missing) and moves the staged one there. One undo step. Returns a summary to compare with BakeData.
function BakeWriter.commit(path: string, targetFolder: Instance | string): Summary
	local seq = getSequence(path)
	local meta = readMeta(seq)
	local recording = ChangeHistoryService:TryBeginRecording("CombatKit bake " .. path)
	local summary: Summary? = nil
	local ok, err = pcall(function()
		local keyframes = 0
		local duration = 0
		for _, inst in seq:GetKeyframes() do
			keyframes += 1
			duration = math.max(duration, (inst :: Keyframe).Time)
		end
		local markers = 0
		for _, mk in meta.markers or {} do
			local host: Keyframe? = nil
			for _, inst in seq:GetKeyframes() do
				if math.abs((inst :: Keyframe).Time - mk.time) < 1e-4 then
					host = inst :: Keyframe
					break
				end
			end
			if not host then
				local nk = Instance.new("Keyframe")
				nk.Time = mk.time
				nk.Parent = seq
				host = nk
			end
			local marker = Instance.new("KeyframeMarker")
			marker.Name = mk.name
			marker.Parent = host
			markers += 1
		end
		local folder = resolveFolder(targetFolder)
		local existing = folder:FindFirstChild(path)
		if existing then
			existing:Destroy()
		end
		seq:SetAttribute(META_ATTR, nil)
		seq.Parent = folder
		summary = { keyframes = keyframes, markers = markers, durationSec = duration, path = folder:GetFullName() .. "." .. path }
	end)
	if recording then
		ChangeHistoryService:FinishRecording(
			recording,
			if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel
		)
	end
	if not ok then
		error(err, 0)
	end
	local staging = stagingFolder(false)
	if staging and #staging:GetChildren() == 0 then
		staging:Destroy()
	end
	return summary :: Summary
end

return BakeWriter
