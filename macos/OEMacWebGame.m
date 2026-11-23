/* SPDX-License-Identifier: GPL-3.0-or-later */
#import "OEMacWebGame.h"
#import <WebKit/WebKit.h>
#import <StoreKit/StoreKit.h>
#import "../ios/OECloudKVS.h"   /* native cloud save (docs/CLOUD_SAVE.md); compiled only with OE_CLOUD_KVS=1; same bundle id + team as the iPhone app, so the same iCloud store */

/* WebKit delivers a physical mouse wheel to a WKWebView as a scroll. AppKit still distinguishes it
   from a trackpad's precise deltas, so claim only the notched, unmodified wheel and send it to the
   game as a zoom request. Precise trackpad scrolling continues through the page's pan path. */
@interface OEGameWebView : WKWebView
@property(nonatomic) BOOL gamePointerActive;
@end

@implementation OEGameWebView
- (void)scrollWheel:(NSEvent *)event {
    NSEventModifierFlags mods=event.modifierFlags&(NSEventModifierFlagCommand|NSEventModifierFlagControl|NSEventModifierFlagOption|NSEventModifierFlagShift);
    NSPoint point=[self convertPoint:event.locationInWindow fromView:nil];
    if (event.hasPreciseScrollingDeltas || mods || event.scrollingDeltaY==0 || !self.gamePointerActive || !NSPointInRect(point,self.bounds)) {
        [super scrollWheel:event]; return;
    }
    CGFloat x=point.x,y=self.bounds.size.height-point.y;
    /* DOM deltaY is positive downward; AppKit's scrolling delta has the opposite sign. */
    CGFloat dy=-event.scrollingDeltaY;
    NSString *source=[NSString stringWithFormat:@"typeof oeWheelZoom==='function'&&oeWheelZoom(%g,%g,%g)",x,y,dy];
    [self evaluateJavaScript:source completionHandler:nil];
}
@end

@interface OEMacWebGame () <WKNavigationDelegate,WKScriptMessageHandler,WKScriptMessageHandlerWithReply>
@property(nonatomic,strong) id cloudObserver;
@property(nonatomic,readwrite,getter=isRunning) BOOL running;
@property(nonatomic,strong) WKWebView *webView;
@property(nonatomic) BOOL appActive;
@property(nonatomic) BOOL gamePlaying;
@property(nonatomic) BOOL introActive;
@property(nonatomic) BOOL introDone;
@property(nonatomic) BOOL muted;
@property(nonatomic,strong) id<NSObject> activity;
@end

@implementation OEMacWebGame

- (void)userContentController:(WKUserContentController *)controller didReceiveScriptMessage:(WKScriptMessage *)message {
    (void)controller;
    if ([message.name isEqualToString:@"openURL"]) { [self openExternalURL:message.body]; return; }
    if ([message.name isEqualToString:@"requestReview"]) { [self requestReviewOncePerVersion]; return; }
    if ([message.name isEqualToString:@"gameActivity"]) {
        self.gamePlaying=[message.body boolValue];
        [self updateActivity];
        return;
    }
    if ([message.name isEqualToString:@"audioMute"]) {
        self.muted=[message.body boolValue];
        [NSUserDefaults.standardUserDefaults setBool:self.muted forKey:@"pe_muted"];
        return;
    }
    if ([message.name isEqualToString:@"pointerRegion"]) {
        if ([self.webView isKindOfClass:OEGameWebView.class]) ((OEGameWebView *)self.webView).gamePointerActive=[message.body boolValue];
        return;
    }
#if DEBUG
    fprintf(stderr,"[page] %s\n",[[message.body description] UTF8String]); fflush(stderr);
#endif
}

/* WKScriptMessageHandlerWithReply: only `oecloud` is registered with a reply, and only in builds with OE_CLOUD_KVS=1. */
- (void)userContentController:(WKUserContentController *)controller didReceiveScriptMessage:(WKScriptMessage *)message replyHandler:(void (^)(id _Nullable, NSString *_Nullable))replyHandler {
    (void)controller;
#if OE_CLOUD_KVS
    replyHandler([message.name isEqualToString:@"oecloud"]?OECloudHandle(message.body):@{@"ok":@NO,@"reason":@"bad-handler"},nil);
#else
    (void)message; replyHandler(@{@"ok":@NO,@"reason":@"not-enabled"},nil);
#endif
}

- (void)openExternalURL:(id)body {
    if (![body isKindOfClass:NSString.class]) return;
    NSURL *url=[NSURL URLWithString:(NSString *)body];
    NSString *host=url.host.lowercaseString, *path=url.path.lowercaseString;
    BOOL ownSite=[host isEqualToString:@"medieval-ages.pages.dev"] || [host isEqualToString:@"nathanaelguitar.github.io"];   /* github.io now only redirects */
    /* Settings > Updates > "Rate Medieval Ages": this game's own store pages only (write-review link / listing), never the review API */
    BOOL ownStore=([host isEqualToString:@"apps.apple.com"] && [path containsString:@"id6821430069"]) ||
        ([host isEqualToString:@"play.google.com"] && [path isEqualToString:@"/store/apps/details"] && [url.query containsString:@"id=com.nathanaelguitar.medievalages"]);
    if (!url || ![url.scheme.lowercaseString isEqualToString:@"https"] || !(ownSite || ownStore)) {
        NSLog(@"Medieval Ages: refused to open %@",body); return;
    }
    [NSWorkspace.sharedWorkspace openURL:url];
}

- (void)requestReviewOncePerVersion {
    NSString *version=[NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleShortVersionString"]?:@"";
    NSUserDefaults *defaults=NSUserDefaults.standardUserDefaults;
    if ([[defaults stringForKey:@"pe_review_prompted_version"] isEqualToString:version]) return;
    if (!NSApp.isActive || !self.webView.window.isKeyWindow) return;
    [defaults setObject:version forKey:@"pe_review_prompted_version"];
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
    [SKStoreReviewController requestReview];
#pragma clang diagnostic pop
    fprintf(stderr,"[native] requested review for %s\n",version.UTF8String); fflush(stderr);
}

- (void)focusGame {
    if (self.introActive) return;
    if (self.webView.window) [self.webView.window makeFirstResponder:self.webView];
}

- (void)showControls {
    if (!self.running) return;
    [self focusGame];
    [self.webView evaluateJavaScript:@"typeof keyCard==='function'&&keyCard()" completionHandler:nil];
}

- (void)runGameCommand:(NSString *)source {
    if (!self.running || !self.webView) return;
    [self focusGame];
    [self.webView evaluateJavaScript:source completionHandler:^(id result, NSError *error) {
        (void)result;
        if (error) NSLog(@"Medieval Ages Mac: game command failed: %@",error.localizedDescription);
    }];
}

- (void)selectArmy {
    [self runGameCommand:@"if(typeof started!=='undefined'&&started&&!over&&!paused){selectArmy();refreshPanel(true)}"];
}

- (void)lookAtSelection {
    [self runGameCommand:@"if(typeof started!=='undefined'&&started&&!over&&!paused){lookAtSelection()}"];
}

- (void)attackNearest {
    [self runGameCommand:@"if(typeof started!=='undefined'&&started&&!over&&!paused){commandSelected()}"];
}

- (void)togglePause {
    [self runGameCommand:@"if(typeof started!=='undefined'&&started&&!over){if(typeof keyCard!=='undefined'&&!keyCard.hidden)keyCard(false);setPaused(!paused)}"];
}

- (void)updateActivity {
    BOOL wanted=self.running&&self.appActive&&self.gamePlaying;
    if (wanted&&!self.activity) {
        self.activity=[NSProcessInfo.processInfo beginActivityWithOptions:NSActivityUserInitiated|NSActivityIdleDisplaySleepDisabled|NSActivityIdleSystemSleepDisabled
            reason:@"Medieval Ages match in progress"];
    } else if (!wanted&&self.activity) {
        [NSProcessInfo.processInfo endActivity:self.activity];
        self.activity=nil;
    }
}

- (void)sendIntroFinishedEvent {
    if (!self.introDone || !self.running || !self.webView) return;
    [self.webView evaluateJavaScript:@"window.OE_INTRO_DONE=true;dispatchEvent(new Event('oe-intro-done'))" completionHandler:nil];
}

- (void)webView:(WKWebView *)webView didFinishNavigation:(WKNavigation *)navigation {
    (void)navigation;
    if ([webView isKindOfClass:OEGameWebView.class]) ((OEGameWebView *)webView).gamePointerActive=NO;
    [self sendIntroFinishedEvent];
    [self focusGame];
    [webView evaluateJavaScript:@"JSON.stringify((()=>{const c=document.querySelector('canvas');return {title:document.title,canvas:!!c,width:c?.width||0,height:c?.height||0,mac:!!window.OE_MAC}})())"
               completionHandler:^(id result, NSError *error) {
        if (error) NSLog(@"Medieval Ages Mac: page validation failed: %@",error.localizedDescription);
        else NSLog(@"Medieval Ages Mac: page loaded %@",result);
    }];
}

- (void)webView:(WKWebView *)webView didFailNavigation:(WKNavigation *)navigation withError:(NSError *)error {
    (void)webView; (void)navigation;
    NSLog(@"Medieval Ages Mac: navigation failed: %@",error.localizedDescription);
}

- (void)webView:(WKWebView *)webView didFailProvisionalNavigation:(WKNavigation *)navigation withError:(NSError *)error {
    (void)webView; (void)navigation;
    NSLog(@"Medieval Ages Mac: provisional navigation failed: %@",error.localizedDescription);
}

- (void)webViewWebContentProcessDidTerminate:(WKWebView *)webView {
    NSLog(@"Medieval Ages Mac: web content process terminated, reloading");
    [webView reload];
}

- (void)startInView:(NSView *)host {
    if (self.running || !host) return;

    self.muted=[NSUserDefaults.standardUserDefaults boolForKey:@"pe_muted"];
    WKWebViewConfiguration *configuration=[WKWebViewConfiguration new];
    configuration.allowsAirPlayForMediaPlayback=NO;
    configuration.mediaTypesRequiringUserActionForPlayback=WKAudiovisualMediaTypeNone;
    [configuration.userContentController addScriptMessageHandler:self name:@"oelog"];
    [configuration.userContentController addScriptMessageHandler:self name:@"openURL"];
    [configuration.userContentController addScriptMessageHandler:self name:@"requestReview"];
    [configuration.userContentController addScriptMessageHandler:self name:@"gameActivity"];
    [configuration.userContentController addScriptMessageHandler:self name:@"audioMute"];
    [configuration.userContentController addScriptMessageHandler:self name:@"pointerRegion"];
#if OE_CLOUD_KVS
    [configuration.userContentController addScriptMessageHandlerWithReply:self contentWorld:WKContentWorld.pageWorld name:@"oecloud"];
#endif
    NSString *injection=[NSString stringWithFormat:@"window.OE_NATIVE_INTRO=true;window.OE_MAC=true;window.OE_MUTED=%@",
        self.muted?@"true":@"false"];
    [configuration.userContentController addUserScript:[[WKUserScript alloc] initWithSource:injection
        injectionTime:WKUserScriptInjectionTimeAtDocumentStart forMainFrameOnly:YES]];

    self.webView=[[OEGameWebView alloc] initWithFrame:host.bounds configuration:configuration];
    self.webView.autoresizingMask=NSViewWidthSizable|NSViewHeightSizable;
    self.webView.navigationDelegate=self;
    self.webView.allowsMagnification=NO;
    self.webView.allowsBackForwardNavigationGestures=NO;
    self.webView.underPageBackgroundColor=NSColor.blackColor;
#if DEBUG
    if (@available(macOS 13.3,*)) self.webView.inspectable=YES;
#endif
    [host addSubview:self.webView];
    self.appActive=NSApp.isActive;
#if OE_CLOUD_KVS
    __weak OEMacWebGame *weakSelf=self;
    self.cloudObserver=OECloudObserve(^(NSString *why){ [weakSelf.webView evaluateJavaScript:[NSString stringWithFormat:@"window.OE_CLOUD_NATIVE&&OE_CLOUD_NATIVE.changed&&OE_CLOUD_NATIVE.changed('%@')",why] completionHandler:nil]; });
#endif

    NSURL *url=[[NSBundle mainBundle] URLForResource:@"index" withExtension:@"html" subdirectory:@"open-empire-mobile"];
    if (url) {
        [self.webView loadFileURL:url allowingReadAccessToURL:url.URLByDeletingLastPathComponent];
    } else {
        NSString *html=@"<html><body style='background:#111;color:white;font:17px -apple-system;text-align:center;padding:40px'>Medieval Ages is missing its bundled index.html.</body></html>";
        [self.webView loadHTMLString:html baseURL:nil];
    }
    self.running=YES;
}

- (void)stop {
    if (!self.running) return;
    self.running=NO;
    self.gamePlaying=NO;
    [self updateActivity];
#if OE_CLOUD_KVS
    if (self.cloudObserver) { [NSNotificationCenter.defaultCenter removeObserver:self.cloudObserver]; self.cloudObserver=nil; }
#endif
    self.webView.navigationDelegate=nil;
    [self.webView.configuration.userContentController removeAllScriptMessageHandlers];
    [self.webView stopLoading];
    [self.webView removeFromSuperview];
    self.webView=nil;
}

- (void)setIntroActive:(BOOL)active {
    _introActive=active;
    if (!active) [self focusGame];
}

- (void)introFinished {
    self.introActive=NO;
    self.introDone=YES;
    [self focusGame];
    [self sendIntroFinishedEvent];
}

- (void)setActive:(BOOL)active {
    if (!self.running) return;
    self.appActive=active;
    [self updateActivity];
    if (active) {
        self.webView.needsLayout=YES;
        [self focusGame];
    }
}

@end
