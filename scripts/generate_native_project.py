"""Deterministic, dependency-free Xcode project metadata generation; never signs/builds."""
from pathlib import Path
import hashlib
import argparse


def identity(label):
    return hashlib.sha256(label.encode()).hexdigest()[:24].upper()


def render(root):
    sources = sorted(p.relative_to(root).as_posix() for folder in ('App', 'DesignSystem', 'Features')
                     for p in (root / folder).rglob('*.swift'))
    entries = []
    def add(label, body):
        entries.append(f'{identity(label)} = {{ {body} }};')
    def ref(label): return identity(label)
    for source in sources:
        add('file:' + source, f'isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = "{source}"; sourceTree = "<group>";')
        add('build:' + source, f'isa = PBXBuildFile; fileRef = {ref("file:" + source)};')
    add('product', 'isa = PBXFileReference; explicitFileType = wrapper.application; path = VITALIS.app; sourceTree = BUILT_PRODUCTS_DIR;')
    add('products', f'isa = PBXGroup; children = ({ref("product")},); name = Products; sourceTree = "<group>";')
    add('main', 'isa = PBXGroup; children = (' + ','.join(ref('file:' + s) for s in sources) + f',{ref("products")},); sourceTree = "<group>";')
    add('sources', 'isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = (' + ','.join(ref('build:' + s) for s in sources) + ',); runOnlyForDeploymentPostprocessing = 0;')
    add('coreBuild', f'isa = PBXBuildFile; productRef = {ref("coreProduct")};')
    add('frameworks', f'isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = ({ref("coreBuild")},); runOnlyForDeploymentPostprocessing = 0;')
    add('resources', 'isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0;')
    add('corePackage', 'isa = XCLocalSwiftPackageReference; relativePath = Core;')
    add('coreProduct', f'isa = XCSwiftPackageProductDependency; package = {ref("corePackage")}; productName = VitalisCore;')
    for configuration in ('Debug', 'Release'):
        add('project' + configuration, f'isa = XCBuildConfiguration; buildSettings = {{ SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = 17.0; SWIFT_VERSION = 5.0; CLANG_ENABLE_MODULES = YES; }}; name = {configuration};')
        settings = ('CODE_SIGN_STYLE = Automatic; DEVELOPMENT_TEAM = ""; GENERATE_INFOPLIST_FILE = YES; '
                    'INFOPLIST_KEY_CFBundleDisplayName = VITALIS; INFOPLIST_KEY_UILaunchScreen_Generation = YES; '
                    'INFOPLIST_KEY_UIApplicationSceneManifest_Generation = YES; '
                    'INFOPLIST_KEY_UISupportedInterfaceOrientations = "UIInterfaceOrientationPortrait UIInterfaceOrientationLandscapeLeft UIInterfaceOrientationLandscapeRight"; '
                    'PRODUCT_BUNDLE_IDENTIFIER = org.vitalis.prototype; PRODUCT_NAME = "$(TARGET_NAME)"; '
                    'MARKETING_VERSION = 0.1.0; CURRENT_PROJECT_VERSION = 1; TARGETED_DEVICE_FAMILY = 1; '
                    'SUPPORTED_PLATFORMS = "iphoneos iphonesimulator"; SUPPORTS_MACCATALYST = NO; '
                    'SWIFT_EMIT_LOC_STRINGS = YES; ')
        settings += 'SWIFT_OPTIMIZATION_LEVEL = "-Onone"; DEBUG_INFORMATION_FORMAT = dwarf;' if configuration == 'Debug' else 'SWIFT_OPTIMIZATION_LEVEL = "-O"; DEBUG_INFORMATION_FORMAT = "dwarf-with-dsym";'
        add('target' + configuration, f'isa = XCBuildConfiguration; buildSettings = {{ {settings} }}; name = {configuration};')
    for owner in ('project', 'target'):
        add(owner + 'Config', f'isa = XCConfigurationList; buildConfigurations = ({ref(owner + "Debug")},{ref(owner + "Release")},); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;')
    add('target', f'isa = PBXNativeTarget; buildConfigurationList = {ref("targetConfig")}; buildPhases = ({ref("sources")},{ref("frameworks")},{ref("resources")},); buildRules = (); dependencies = (); name = VITALIS; packageProductDependencies = ({ref("coreProduct")},); productName = VITALIS; productReference = {ref("product")}; productType = "com.apple.product-type.application";')
    add('project', f'isa = PBXProject; attributes = {{ LastUpgradeCheck = 1500; }}; buildConfigurationList = {ref("projectConfig")}; compatibilityVersion = "Xcode 14.0"; developmentRegion = uk; knownRegions = (uk,en,Base,); mainGroup = {ref("main")}; productRefGroup = {ref("products")}; projectDirPath = ""; projectRoot = ""; packageReferences = ({ref("corePackage")},); targets = ({ref("target")},);')
    project = '// !$*UTF8*$!\n{ archiveVersion = 1; classes = {}; objectVersion = 56; objects = {\n' + '\n'.join(entries) + f'\n}}; rootObject = {ref("project")}; }}\n'
    buildable = f'<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{ref("target")}" BuildableName="VITALIS.app" BlueprintName="VITALIS" ReferencedContainer="container:VITALIS.xcodeproj"/>'
    scheme = f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="1500" version="1.3">
<BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries><BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="YES" buildForArchiving="YES" buildForAnalyzing="YES">{buildable}</BuildActionEntry></BuildActionEntries></BuildAction>
<LaunchAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" launchStyle="0" useCustomWorkingDirectory="NO" ignoresPersistentStateOnLaunch="NO" debugDocumentVersioning="YES" allowLocationSimulation="YES"><BuildableProductRunnable runnableDebuggingMode="0">{buildable}</BuildableProductRunnable></LaunchAction>
<ProfileAction buildConfiguration="Release" shouldUseLaunchSchemeArgsEnv="YES" savedToolIdentifier="" useCustomWorkingDirectory="NO" debugDocumentVersioning="YES"><BuildableProductRunnable runnableDebuggingMode="0">{buildable}</BuildableProductRunnable></ProfileAction>
<AnalyzeAction buildConfiguration="Debug"/><ArchiveAction buildConfiguration="Release" revealArchiveInOrganizer="YES"/>
</Scheme>
'''
    return {'VITALIS.xcodeproj/project.pbxproj': project,
            'VITALIS.xcodeproj/xcshareddata/xcschemes/VITALIS.xcscheme': scheme}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--check', action='store_true'); args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / 'native/VITALIS'
    for relative, content in render(root).items():
        path = root / relative
        if args.check:
            assert path.read_text(encoding='utf-8') == content, relative
        else:
            if path.exists() and path.read_text(encoding='utf-8') != content:
                raise SystemExit('Existing project differs; review it rather than overwrite.')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf-8', newline='\n')
    print('PASS: deterministic Xcode metadata' + (' matches.' if args.check else ' created.'))


if __name__ == '__main__': main()
