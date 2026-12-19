"""Guard the current original's duplicated FText key without hiding new collisions."""

import unittest

from scripts.release_v24 import install, resolve_property_collision


class CollisionPolicyTests(unittest.TestCase):
    def test_install_cannot_run_before_vanilla_launch_confirmation(self):
        with self.assertRaisesRegex(ValueError, 'User-confirmed vanilla'):
            install()

    def setUp(self):
        self.key = '37D0F66F4E5FC9E315F6CA90E1669C14'
        self.sources = ['Charges a beam that cuts through enemies.', 'Charges a piercing beam.']
        self.inventory = [
            dict(namespace='', key=self.key, source=source,
                 occurrences=[dict(asset='Untitled_Space_Game/Content/SpaceGame/DataAssets/Weapons/'
                                   + ['DA_Weapon_Drone_PhaseBeam.uexp', 'DA_Weapon_PhaseBeam.uexp'][i],
                                   offset=[354, 286][i], kind='property')])
            for i, source in enumerate(self.sources)
        ]
        self.rows = [dict(namespace='', key=self.key, source=self.sources[0], target='光束')]
        self.report = dict(droppedIdentityCollisions=[self.inventory[1]])
        self.displays = {source: '蓄力发射光束。' for source in self.sources}

    def test_shared_crc_key_is_omitted_but_both_property_fallbacks_are_recorded(self):
        rows, report = resolve_property_collision(self.inventory, self.rows, self.report, self.displays)
        self.assertEqual(rows, [])
        self.assertEqual(report['droppedIdentityCollisions'], [])
        self.assertEqual({row['source'] for row in report['resolvedIdentityCollisions'][0]['variants']}, set(self.sources))

    def test_other_keys_cannot_inherit_the_exception(self):
        self.report['droppedIdentityCollisions'][0]['key'] = 'other'
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            resolve_property_collision(self.inventory, self.rows, self.report, self.displays)

    def test_changed_sources_or_bytecode_are_rejected(self):
        self.inventory[0]['occurrences'][0]['kind'] = 'textconst'
        with self.assertRaisesRegex(ValueError, 'property-only'):
            resolve_property_collision(self.inventory, self.rows, self.report, self.displays)

    def test_changed_phase_beam_locations_are_rejected(self):
        self.inventory[0]['occurrences'][0]['offset'] += 1
        with self.assertRaisesRegex(ValueError, 'locations changed'):
            resolve_property_collision(self.inventory, self.rows, self.report, self.displays)

    def test_shop_conflict_uses_exact_current_property_not_old_native_literal(self):
        identity = dict(namespace='ShopWidget', key='RepairMaxFullButtonText')
        current = dict(**identity, source='FULL', occurrences=[dict(
            asset='Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Shop/WBP_UI_Shop.uexp',
            offset=6734, kind='property')])
        native = dict(**identity, source='FULL REPAIR', origin='0x144d7ca98')
        rows, report = resolve_property_collision([current], [dict(**identity, source='FULL', target='已满')],
                                                  dict(droppedIdentityCollisions=[native]), {'FULL': '已满'})
        self.assertEqual(rows, [])
        self.assertEqual(report['resolvedIdentityCollisions'][0]['excludedNative'], native)
        current['occurrences'][0]['kind'] = 'textconst'
        with self.assertRaisesRegex(ValueError, 'evidence changed'):
            resolve_property_collision([current], [], dict(droppedIdentityCollisions=[native]), {'FULL': '已满'})


if __name__ == '__main__':
    unittest.main()
