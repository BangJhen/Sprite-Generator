import json
import math
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from sprite_generator.pose import generate_pose_sequence, load_rig, pose_at_phase, save_pose_sequence


RIG_PATH = Path(__file__).resolve().parents[1] / "assets" / "character_rig.json"


class PoseSequenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rig = load_rig(RIG_PATH)

    def test_idle_loop_is_periodic_and_keeps_feet_planted(self):
        start = pose_at_phase(self.rig, "idle", 0.0, intensity=0.6)
        end = pose_at_phase(self.rig, "idle", 2 * math.pi, intensity=0.6)

        for name in start["joints"]:
            for coordinate in (0, 1):
                self.assertAlmostEqual(start["joints"][name][coordinate], end["joints"][name][coordinate], places=6)
        for side in ("left", "right"):
            self.assertEqual(start["joints"][f"{side}_ankle"], tuple(self.rig["joints"][f"{side}_ankle"]))
            mid = pose_at_phase(self.rig, "idle", math.pi, intensity=0.6)["joints"]
            base = self.rig["joints"]
            for first, second in (("hip", "knee"), ("knee", "ankle")):
                self.assertAlmostEqual(
                    math.dist(mid[f"{side}_{first}"], mid[f"{side}_{second}"]),
                    math.dist(base[f"{side}_{first}"], base[f"{side}_{second}"]),
                    delta=0.1,
                )

    def test_walk_legs_move_oppositely_while_bone_lengths_stay_constant(self):
        pose = pose_at_phase(self.rig, "walk", math.pi / 2, intensity=0.6, facing="front")
        joints = pose["joints"]
        base = self.rig["joints"]

        self.assertAlmostEqual(joints["left_ankle"][0], base["left_ankle"][0], delta=0.1)
        self.assertLess(joints["right_ankle"][0], base["right_ankle"][0])
        self.assertNotEqual(joints["left_ankle"][1], joints["right_ankle"][1])
        for side in ("left", "right"):
            for middle, end in (("hip", "knee"), ("knee", "ankle")):
                first = f"{side}_{middle}"
                second = f"{side}_{end}"
                expected = math.dist(base[first], base[second])
                actual = math.dist(joints[first], joints[second])
                self.assertAlmostEqual(actual, expected, delta=0.1)

    def test_walk_contact_foot_stays_on_reference_ground_line(self):
        base = self.rig["joints"]
        for index in range(32):
            pose = pose_at_phase(self.rig, "walk", 2 * math.pi * index / 32, intensity=0.6,
                                 facing="front")
            for side in ("left", "right"):
                if pose["foot_contact"][side]:
                    self.assertAlmostEqual(
                        pose["joints"][f"{side}_ankle"][1],
                        base[f"{side}_ankle"][1],
                        delta=0.1,
                    )

    def test_sequence_exports_reopenable_json_and_preview(self):
        sequence = generate_pose_sequence(self.rig, "walk", frame_count=8, fps=10, intensity=0.6)
        self.assertEqual(len(sequence["frames"]), 8)
        self.assertEqual([frame["index"] for frame in sequence["frames"]], list(range(8)))

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            save_pose_sequence(sequence, self.rig, output)
            restored = json.loads((output / "pose_sequence.json").read_text())
            self.assertEqual(restored["animation"], "walk")
            self.assertEqual(len(restored["frames"]), 8)
            with Image.open(output / "pose_preview.gif") as preview:
                self.assertEqual(preview.n_frames, 8)
            with Image.open(output / "pose_contact_sheet.png") as sheet:
                self.assertGreater(sheet.width, sheet.height)

    def test_jump_has_crouch_airtime_and_landing(self):
        sequence = generate_pose_sequence(self.rig, "jump", frame_count=13, fps=12, intensity=0.7)
        frames = sequence["frames"]
        base = self.rig["joints"]

        self.assertFalse(sequence["loop"])
        self.assertEqual(frames[0]["joints"], frames[-1]["joints"])
        self.assertGreater(frames[2]["joints"]["pelvis"][1], base["pelvis"][1])
        self.assertLess(frames[6]["joints"]["pelvis"][1], base["pelvis"][1] - 50)
        self.assertEqual(frames[0]["foot_contact"], {"left": True, "right": True})
        self.assertEqual(frames[6]["foot_contact"], {"left": False, "right": False})
        self.assertEqual(frames[-1]["foot_contact"], {"left": True, "right": True})

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            save_pose_sequence(sequence, self.rig, output)
            with Image.open(output / "pose_preview.gif") as preview:
                self.assertNotIn("loop", preview.info)
            with Image.open(output / "pose_contact_sheet.png") as sheet:
                self.assertLessEqual(sheet.width, 2000)
                self.assertGreater(sheet.height, 512)

    def test_jump_preserves_leg_lengths_and_grounded_ankles(self):
        base = self.rig["joints"]
        for index in range(41):
            pose = pose_at_phase(self.rig, "jump", 2 * math.pi * index / 40, intensity=0.7)
            joints = pose["joints"]
            for side in ("left", "right"):
                for first, second in (("hip", "knee"), ("knee", "ankle")):
                    a, b = f"{side}_{first}", f"{side}_{second}"
                    self.assertAlmostEqual(math.dist(joints[a], joints[b]), math.dist(base[a], base[b]), delta=0.1)
                if pose["foot_contact"][side]:
                    self.assertAlmostEqual(joints[f"{side}_ankle"][1], base[f"{side}_ankle"][1], delta=0.1)

    def test_zero_intensity_jump_stays_grounded(self):
        pose = pose_at_phase(self.rig, "jump", math.pi, intensity=0.0)
        self.assertEqual(pose["foot_contact"], {"left": True, "right": True})
        self.assertEqual(pose["joints"]["pelvis"], tuple(self.rig["joints"]["pelvis"]))

    def test_jump_has_arm_drive_and_staggered_air_pose(self):
        pose = pose_at_phase(self.rig, "jump", math.pi, intensity=0.7)
        joints = pose["joints"]
        for side in ("left", "right"):
            self.assertLess(joints[f"{side}_wrist"][1], joints[f"{side}_shoulder"][1] - 50)
            for first, second in (("shoulder", "elbow"), ("elbow", "wrist")):
                a, b = f"{side}_{first}", f"{side}_{second}"
                expected = math.dist(self.rig["joints"][a], self.rig["joints"][b])
                self.assertAlmostEqual(math.dist(joints[a], joints[b]), expected, delta=0.1)
        self.assertGreater(abs(joints["left_ankle"][1] - joints["right_ankle"][1]), 5)

    def test_jump_launch_does_not_pause_after_takeoff(self):
        ys = [pose_at_phase(self.rig, "jump", 2 * math.pi * t, intensity=0.7)["joints"]["pelvis"][1]
              for t in (0.30, 0.31, 0.32)]
        self.assertLess(ys[1] - ys[0], ys[2] - ys[1])

    def test_walk_stance_foot_does_not_slide(self):
        positions = []
        for progress in (0.03, 0.10, 0.20):
            pose = pose_at_phase(self.rig, "walk", 2 * math.pi * progress, intensity=0.6,
                                 facing="front")
            self.assertTrue(pose["foot_contact"]["left"])
            positions.append(pose["joints"]["left_ankle"])
        for point in positions[1:]:
            self.assertAlmostEqual(point[0], positions[0][0], delta=0.1)
            self.assertAlmostEqual(point[1], positions[0][1], delta=0.1)

    def test_idle_breath_changes_chest_width(self):
        narrow = pose_at_phase(self.rig, "idle", math.pi / 2, intensity=0.6)["joints"]
        wide = pose_at_phase(self.rig, "idle", 3 * math.pi / 2, intensity=0.6)["joints"]
        narrow_width = narrow["right_shoulder"][0] - narrow["left_shoulder"][0]
        wide_width = wide["right_shoulder"][0] - wide["left_shoulder"][0]
        self.assertGreater(abs(wide_width - narrow_width), 1)

    def test_idle_and_walk_preserve_arm_lengths(self):
        base = self.rig["joints"]
        for motion in ("idle", "walk"):
            for index in range(24):
                joints = pose_at_phase(self.rig, motion, 2 * math.pi * index / 24,
                                       intensity=0.8, facing="front")["joints"]
                for side in ("left", "right"):
                    for first, second in (("shoulder", "elbow"), ("elbow", "wrist")):
                        a, b = f"{side}_{first}", f"{side}_{second}"
                        self.assertAlmostEqual(math.dist(joints[a], joints[b]), math.dist(base[a], base[b]), delta=0.1)

    def test_sequences_name_their_motion_phases(self):
        expected = {
            "idle": {"inhale", "exhale"},
            "walk": {"contact", "down", "passing", "high"},
            "jump": {"anticipation", "takeoff", "ascent", "apex", "descent", "landing", "recovery"},
        }
        for motion, names in expected.items():
            sequence = generate_pose_sequence(self.rig, motion, frame_count=24, fps=24, intensity=0.7)
            self.assertTrue(names.issubset({frame["pose_name"] for frame in sequence["frames"]}))

    def test_jump_joints_do_not_pop_at_takeoff_or_landing_boundaries(self):
        for before, after in ((0.289, 0.290), (0.290, 0.291), (0.819, 0.820), (0.820, 0.821)):
            first = pose_at_phase(self.rig, "jump", 2 * math.pi * before, intensity=0.7)["joints"]
            second = pose_at_phase(self.rig, "jump", 2 * math.pi * after, intensity=0.7)["joints"]
            for name in first:
                self.assertLess(math.dist(first[name], second[name]), 10, name)

    def test_side_walk_has_eight_distinct_frames_and_direction(self):
        right = generate_pose_sequence(self.rig, "walk", frame_count=8, fps=8, intensity=0.7,
                                       facing="right")
        left = generate_pose_sequence(self.rig, "walk", frame_count=8, fps=8, intensity=0.7,
                                      facing="left")
        center = self.rig["joints"]["pelvis"][0]
        self.assertEqual(right["facing"], "right")
        self.assertEqual(left["facing"], "left")
        self.assertEqual(len(right["frames"]), 8)
        self.assertNotEqual(right["frames"][0]["joints"], right["frames"][-1]["joints"])
        for right_frame, left_frame in zip(right["frames"], left["frames"]):
            for name, (x, y) in right_frame["joints"].items():
                mirror_x, mirror_y = left_frame["joints"][name]
                self.assertAlmostEqual(x + mirror_x, 2 * center, delta=0.01)
                self.assertAlmostEqual(y, mirror_y, delta=0.01)

    def test_side_walk_swings_arms_against_legs_and_plants_foot_in_world(self):
        sequence = generate_pose_sequence(self.rig, "walk", frame_count=8, fps=8, intensity=0.7,
                                          facing="right")
        first, second = sequence["frames"][0], sequence["frames"][1]
        center = self.rig["joints"]["pelvis"][0]
        self.assertGreater(first["joints"]["left_ankle"][0], center)
        self.assertLess(first["joints"]["left_wrist"][0], center)
        self.assertTrue(first["foot_contact"]["left"])
        self.assertTrue(second["foot_contact"]["left"])
        planted = [frame["joints"]["left_ankle"][0] + frame["root_motion_x"]
                   for frame in (first, second)]
        self.assertAlmostEqual(planted[0], planted[1], delta=0.1)

    def test_side_idle_and_jump_preserve_direction_and_ground_contacts(self):
        center = self.rig["joints"]["pelvis"][0]
        for motion in ("idle", "jump"):
            right = generate_pose_sequence(self.rig, motion, frame_count=8, fps=8,
                                           intensity=0.6, facing="right")
            left = generate_pose_sequence(self.rig, motion, frame_count=8, fps=8,
                                          intensity=0.6, facing="left")
            self.assertEqual(len(right["frames"]), 8)
            self.assertTrue(right["frames"][0]["foot_contact"]["left"])
            for right_frame, left_frame in zip(right["frames"], left["frames"]):
                for name, (x, y) in right_frame["joints"].items():
                    mirror_x, mirror_y = left_frame["joints"][name]
                    self.assertAlmostEqual(x + mirror_x, 2 * center, delta=0.01)
                    self.assertAlmostEqual(y, mirror_y, delta=0.01)
            if motion == "jump":
                self.assertFalse(right["frames"][4]["foot_contact"]["left"])
                self.assertFalse(right["frames"][4]["foot_contact"]["right"])
                apex = right["frames"][4]["joints"]
                for side in ("left", "right"):
                    self.assertGreater(apex[f"{side}_wrist"][0], apex[f"{side}_shoulder"][0])
                    self.assertLess(apex[f"{side}_wrist"][1], apex[f"{side}_shoulder"][1])


if __name__ == "__main__":
    unittest.main()
