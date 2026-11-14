/* SPDX-License-Identifier: GPL-3.0-or-later */
#import <Cocoa/Cocoa.h>
#import "OEMacIntroView.h"
#import "OEMacWebGame.h"

@interface OEMacAppDelegate : NSObject <NSApplicationDelegate>
@property(nonatomic,strong) NSWindow *window;
@property(nonatomic,strong) OEMacWebGame *webGame;
@property(nonatomic,strong) OEMacIntroView *introView;
@end

@implementation OEMacAppDelegate

- (void)installMenu {
    NSMenu *mainMenu=[NSMenu new];
    NSMenuItem *appItem=[[NSMenuItem alloc] initWithTitle:@"Medieval Ages" action:nil keyEquivalent:@""];
    NSMenuItem *fileItem=[[NSMenuItem alloc] initWithTitle:@"File" action:nil keyEquivalent:@""];
    NSMenuItem *editItem=[[NSMenuItem alloc] initWithTitle:@"Edit" action:nil keyEquivalent:@""];
    NSMenuItem *viewItem=[[NSMenuItem alloc] initWithTitle:@"View" action:nil keyEquivalent:@""];
    NSMenuItem *gameItem=[[NSMenuItem alloc] initWithTitle:@"Game" action:nil keyEquivalent:@""];
    NSMenuItem *windowItem=[[NSMenuItem alloc] initWithTitle:@"Window" action:nil keyEquivalent:@""];
    NSMenuItem *helpItem=[[NSMenuItem alloc] initWithTitle:@"Help" action:nil keyEquivalent:@""];
    [mainMenu addItem:appItem]; [mainMenu addItem:fileItem]; [mainMenu addItem:editItem]; [mainMenu addItem:viewItem];
    [mainMenu addItem:gameItem]; [mainMenu addItem:windowItem]; [mainMenu addItem:helpItem];

    NSMenu *appMenu=[NSMenu new];
    [appMenu addItemWithTitle:@"About Medieval Ages" action:@selector(orderFrontStandardAboutPanel:) keyEquivalent:@""];
    [appMenu addItem:NSMenuItem.separatorItem];
    [appMenu addItemWithTitle:@"Hide Medieval Ages" action:@selector(hide:) keyEquivalent:@"h"];
    NSMenuItem *hideOthers=[appMenu addItemWithTitle:@"Hide Others" action:@selector(hideOtherApplications:) keyEquivalent:@"h"];
    hideOthers.keyEquivalentModifierMask=NSEventModifierFlagCommand|NSEventModifierFlagOption;
    [appMenu addItemWithTitle:@"Show All" action:@selector(unhideAllApplications:) keyEquivalent:@""];
    [appMenu addItem:NSMenuItem.separatorItem];
    [appMenu addItemWithTitle:@"Quit Medieval Ages" action:@selector(terminate:) keyEquivalent:@"q"];
    appItem.submenu=appMenu;

    NSMenu *fileMenu=[NSMenu new];
    [fileMenu addItemWithTitle:@"Close Window" action:@selector(performClose:) keyEquivalent:@"w"];
    fileItem.submenu=fileMenu;

    NSMenu *editMenu=[NSMenu new];
    [editMenu addItemWithTitle:@"Undo" action:NSSelectorFromString(@"undo:") keyEquivalent:@"z"];
    [editMenu addItemWithTitle:@"Redo" action:NSSelectorFromString(@"redo:") keyEquivalent:@"Z"];
    [editMenu addItem:NSMenuItem.separatorItem];
    [editMenu addItemWithTitle:@"Cut" action:@selector(cut:) keyEquivalent:@"x"];
    [editMenu addItemWithTitle:@"Copy" action:@selector(copy:) keyEquivalent:@"c"];
    [editMenu addItemWithTitle:@"Paste" action:@selector(paste:) keyEquivalent:@"v"];
    NSMenuItem *selectAll=[editMenu addItemWithTitle:@"Select All" action:@selector(selectAllFromMenu:) keyEquivalent:@"a"];
    selectAll.target=self;
    editItem.submenu=editMenu;

    NSMenu *viewMenu=[NSMenu new];
    NSMenuItem *full=[viewMenu addItemWithTitle:@"Enter Full Screen" action:@selector(toggleFullScreen:) keyEquivalent:@"f"];
    full.keyEquivalentModifierMask=NSEventModifierFlagCommand|NSEventModifierFlagControl;
    viewItem.submenu=viewMenu;

    NSMenu *gameMenu=[NSMenu new];
    NSMenuItem *pause=[gameMenu addItemWithTitle:@"Pause or Resume" action:@selector(togglePause:) keyEquivalent:@"p"];
    pause.target=self;
    [gameMenu addItem:NSMenuItem.separatorItem];
    NSMenuItem *army=[gameMenu addItemWithTitle:@"Select Army" action:@selector(selectArmy:) keyEquivalent:@"k"];
    army.keyEquivalentModifierMask=NSEventModifierFlagCommand|NSEventModifierFlagShift;
    army.target=self;
    NSMenuItem *look=[gameMenu addItemWithTitle:@"Look at Selection" action:@selector(lookAtSelection:) keyEquivalent:@"l"];
    look.keyEquivalentModifierMask=NSEventModifierFlagCommand|NSEventModifierFlagShift;
    look.target=self;
    NSMenuItem *nearest=[gameMenu addItemWithTitle:@"Attack Nearest Enemy" action:@selector(attackNearest:) keyEquivalent:@"n"];
    nearest.keyEquivalentModifierMask=NSEventModifierFlagCommand|NSEventModifierFlagShift;
    nearest.target=self;
    gameItem.submenu=gameMenu;

    NSMenu *winMenu=[NSMenu new];
    [winMenu addItemWithTitle:@"Minimize" action:@selector(performMiniaturize:) keyEquivalent:@"m"];
    [winMenu addItemWithTitle:@"Zoom" action:@selector(performZoom:) keyEquivalent:@""];
    [winMenu addItem:NSMenuItem.separatorItem];
    [winMenu addItemWithTitle:@"Bring All to Front" action:@selector(arrangeInFront:) keyEquivalent:@""];
    windowItem.submenu=winMenu;
    NSApp.windowsMenu=winMenu;

    NSMenu *helpMenu=[NSMenu new];
    NSMenuItem *controls=[helpMenu addItemWithTitle:@"Game Controls" action:@selector(showControls:) keyEquivalent:@"/"];
    controls.target=self;
    helpItem.submenu=helpMenu;
    NSApp.helpMenu=helpMenu;
    NSApp.mainMenu=mainMenu;
}

- (void)buildWindow {
    NSRect frame=NSMakeRect(0,0,1280,800);
    NSWindowStyleMask style=NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskMiniaturizable|NSWindowStyleMaskResizable;
    self.window=[[NSWindow alloc] initWithContentRect:frame styleMask:style backing:NSBackingStoreBuffered defer:NO];
    self.window.title=@"Medieval Ages";
    self.window.contentMinSize=NSMakeSize(1024,640);
    self.window.backgroundColor=NSColor.blackColor;
    self.window.appearance=[NSAppearance appearanceNamed:NSAppearanceNameDarkAqua];
    self.window.collectionBehavior=NSWindowCollectionBehaviorFullScreenPrimary;
    self.window.titlebarAppearsTransparent=YES;
    self.window.contentView.wantsLayer=YES;
    self.window.contentView.layer.backgroundColor=NSColor.blackColor.CGColor;
    [self.window setFrameAutosaveName:@"MedievalAgesGameWindow"];
    if (![self.window setFrameUsingName:@"MedievalAgesGameWindow"]) [self.window center];
    [self.window makeKeyAndOrderFront:nil];
}

- (void)playIntro {
    NSURL *url=[NSBundle.mainBundle URLForResource:@"intro" withExtension:@"mp4" subdirectory:@"open-empire-mobile"];
    if (!url) { [self.webGame introFinished]; return; }
    BOOL showSkip=[NSUserDefaults.standardUserDefaults boolForKey:@"pe_intro_seen"];
    BOOL muted=[NSUserDefaults.standardUserDefaults boolForKey:@"pe_muted"];
    __block OEMacIntroView *intro=nil;
    intro=[[OEMacIntroView alloc] initWithFrame:self.window.contentView.bounds URL:url showSkip:showSkip muted:muted
        completion:^(BOOL watched) {
        if (watched) [NSUserDefaults.standardUserDefaults setBool:YES forKey:@"pe_intro_seen"];
        [self.webGame introFinished];
        [NSAnimationContext runAnimationGroup:^(NSAnimationContext *context) {
            context.duration=0.55;
            intro.animator.alphaValue=0;
        } completionHandler:^{
            [intro removeFromSuperview];
            if (self.introView==intro) self.introView=nil;
            [self.webGame focusGame];
        }];
    }];
    intro.autoresizingMask=NSViewWidthSizable|NSViewHeightSizable;
    self.introView=intro;
    [self.window.contentView addSubview:intro];
    [self.window makeFirstResponder:intro];
}

- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    (void)notification;
    [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
    [self installMenu];
    [self buildWindow];
    self.webGame=[OEMacWebGame new];
    [self.webGame setIntroActive:YES];
    [self.webGame startInView:self.window.contentView];
    /* The intro film is gone (2026-11), as on iPhone: the app opens straight on the game. playIntro is kept unused. */
    [self.webGame introFinished];
    [NSApp activateIgnoringOtherApps:YES];
}

- (void)applicationDidBecomeActive:(NSNotification *)notification {
    (void)notification;
    [self.webGame setActive:YES];
}

- (void)applicationWillResignActive:(NSNotification *)notification {
    (void)notification;
    [self.webGame setActive:NO];
}

- (void)applicationWillTerminate:(NSNotification *)notification {
    (void)notification;
    [self.webGame stop];
}

- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender {
    (void)sender; return YES;
}

- (void)showControls:(id)sender { (void)sender; [self.webGame showControls]; }
- (void)selectAllFromMenu:(id)sender {
    (void)sender;
    if (self.webGame) [self.webGame selectArmy];
    else [self.window.contentView selectAll:nil];
}
- (void)togglePause:(id)sender { (void)sender; [self.webGame togglePause]; }
- (void)selectArmy:(id)sender { (void)sender; [self.webGame selectArmy]; }
- (void)lookAtSelection:(id)sender { (void)sender; [self.webGame lookAtSelection]; }
- (void)attackNearest:(id)sender { (void)sender; [self.webGame attackNearest]; }

@end

static OEMacAppDelegate *appDelegate;

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSApplication *application=NSApplication.sharedApplication;
        appDelegate=[OEMacAppDelegate new];
        application.delegate=appDelegate;
        return NSApplicationMain(argc,argv);
    }
}
