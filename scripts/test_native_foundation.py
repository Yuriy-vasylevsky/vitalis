"""Windows structural/security checks only. These are NOT Swift compiler/runtime tests."""
from pathlib import Path
import importlib.util
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'native/VITALIS'
spec = importlib.util.spec_from_file_location('project_generator', ROOT / 'scripts/generate_native_project.py')
generator = importlib.util.module_from_spec(spec); spec.loader.exec_module(generator)


class FoundationStructureTests(unittest.TestCase):
    def test_generated_metadata_matches_all_current_sources(self):
        for name, expected in generator.render(NATIVE).items():
            self.assertEqual((NATIVE / name).read_text(encoding='utf-8'), expected)

    def test_pbx_object_references_are_defined_and_unique(self):
        content = (NATIVE / 'VITALIS.xcodeproj/project.pbxproj').read_text()
        definitions = re.findall(r'^([A-F0-9]{24}) =', content, re.M)
        self.assertEqual(len(definitions), len(set(definitions)))
        self.assertEqual(set(re.findall(r'\b[A-F0-9]{24}\b', content)), set(definitions))

    def test_shared_scheme_points_to_app_target(self):
        tree = ET.parse(NATIVE / 'VITALIS.xcodeproj/xcshareddata/xcschemes/VITALIS.xcscheme')
        for item in tree.findall('.//BuildableReference'):
            self.assertEqual(item.attrib['BlueprintIdentifier'], generator.identity('target'))
            self.assertEqual(item.attrib['ReferencedContainer'], 'container:VITALIS.xcodeproj')

    def test_platform_independent_core_has_no_apple_ui_or_network_dependencies(self):
        for path in (NATIVE / 'Core/Sources').rglob('*.swift'):
            imports = re.findall(r'^import (\w+)', path.read_text(), re.M)
            self.assertEqual(imports, ['Foundation'])
        package = (NATIVE / 'Core/Package.swift').read_text()
        self.assertNotIn('.package(', package)

    def test_presentation_does_not_import_services_or_use_databases(self):
        for folder in ('Features', 'DesignSystem'):
            for path in (NATIVE / folder).rglob('*.swift'):
                content = path.read_text(encoding='utf-8')
                self.assertNotRegex(content, r'import (HealthKit|VitalisCore|SQLite3|FoundationNetworking)\b')
                self.assertNotRegex(content, r'URLSession|sqlite3_|HKHealthStore|LocalHealthRepository')

    def test_no_health_entitlements_signing_secrets_or_health_inputs(self):
        for path in NATIVE.rglob('*'):
            if not path.is_file(): continue
            self.assertNotIn(path.suffix, {'.entitlements', '.p8', '.p12', '.pem', '.key', '.mobileprovision', '.sqlite', '.db', '.zip'})
        project = (NATIVE / 'VITALIS.xcodeproj/project.pbxproj').read_text()
        self.assertNotIn('CODE_SIGN_ENTITLEMENTS', project)
        self.assertNotIn('SystemCapabilities', project)
        self.assertIn('DEVELOPMENT_TEAM = ""', project)
        swift = '\n'.join(p.read_text(encoding='utf-8') for p in NATIVE.rglob('*.swift'))
        self.assertNotRegex(swift, r'import HealthKit\b|URLSession|HKHealthStore|https?://')

    def test_dashboard_is_explicitly_empty_and_does_not_calculate_scores(self):
        state = (NATIVE / 'Features/Dashboard/DashboardState.swift').read_text(encoding='utf-8')
        self.assertIn('scoreText: "—"', state)
        self.assertNotRegex(state, r'\b(Double|Float|Int|Date|Calendar)\b')
        sphere = (NATIVE / 'DesignSystem/EnergySphere.swift').read_text(encoding='utf-8')
        self.assertNotRegex(sphere, r'\b(VitalisCore|HealthSample|DashboardState|RecoveryScore)\b')
        self.assertIn('accessibilityReduceMotion', sphere)
        self.assertIn('isLowPowerModeEnabled', sphere)
        self.assertIn('scenePhase == .active', sphere)

    def test_views_take_screen_styles_from_tokens(self):
        for path in (NATIVE / 'Features').rglob('*.swift'):
            content = path.read_text(encoding='utf-8')
            self.assertNotRegex(content, r'Color\(|\.font\(\.system|cornerRadius:\s*\d|\.padding\(\d')


if __name__ == '__main__': unittest.main(verbosity=2)
