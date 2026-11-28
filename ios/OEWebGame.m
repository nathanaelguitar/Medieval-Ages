/* SPDX-License-Identifier: GPL-3.0-or-later */
#import "OEWebGame.h"
#import <WebKit/WebKit.h>
#import <StoreKit/StoreKit.h>
#import "OECloudKVS.h"   /* native cloud save (docs/CLOUD_SAVE.md); compiled only with OE_CLOUD_KVS=1 */

@interface OEWebGame () <WKNavigationDelegate,WKScriptMessageHandler,WKScriptMessageHandlerWithReply>
@property(nonatomic,readwrite,getter=isRunning) BOOL running;
@property(nonatomic,strong) id cloudObserver;
@property(nonatomic,strong) WKWebView *webView;
@property(nonatomic) BOOL muted;
@end

@implementation OEWebGame

/* Page-to-native messages (window.webkit.messageHandlers.<name>.postMessage):
   oelog          print a string to stderr, which `devicectl device process launch --console` streams.
   openURL        open a https URL on medieval-ages.pages.dev (or the old nathanaelguitar.github.io) in Safari.
   requestReview  ask StoreKit for the system rating prompt, at most once per app version.
   audioMute      persist the game's all-sound switch for the next native intro.
   oecloud        (only when built with OE_CLOUD_KVS=1) cloud save: {op:info|get|set|remove,key,val}, answered with a reply dictionary (OECloudKVS.h). */
- (void)userContentController:(WKUserContentController *)controller didReceiveScriptMessage:(WKScriptMessage *)message {
    (void)controller;
    if ([message.name isEqualToString:@"openURL"]) { [self openExternalURL:message.body]; return; }
    if ([message.name isEqualToString:@"requestReview"]) { [self requestReviewOncePerVersion]; return; }
    if ([message.name isEqualToString:@"audioMute"]) {
        self.muted=[message.body boolValue];
        [NSUserDefaults.standardUserDefaults setBool:self.muted forKey:@"pe_muted"];
        return;
    }
#if DEBUG
    if ([message.name isEqualToString:@"oefile"]) { [self writeProbeFile:message.body]; return; }
#endif
    fprintf(stderr,"[page] %s\n",[[message.body description] UTF8String]); fflush(stderr);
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

#if DEBUG
/* The multiplayer probe (ios/WebGame/mpprobe.js, tools/mp/ios_probe.sh): launched with the argument -mpprobe, the page gets window.OE_MPPROBE and may write its
   report to Documents/mpprobe.json (copy it off with `devicectl device copy from`). Debug builds only; a normal launch has neither the flag nor the handler. */
- (BOOL)mpProbeRequested { return [NSProcessInfo.processInfo.arguments containsObject:@"-mpprobe"]; }
- (void)writeProbeFile:(id)body {
    if (![body isKindOfClass:NSString.class] || ![self mpProbeRequested]) return;
    NSString *dir=NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES).firstObject;
    NSError *err=nil;
    [(NSString *)body writeToFile:[dir stringByAppendingPathComponent:@"mpprobe.json"] atomically:YES encoding:NSUTF8StringEncoding error:&err];
    fprintf(stderr,"[native] mpprobe.json %s\n",err?err.localizedDescription.UTF8String:"written"); fflush(stderr);
}
#endif

/* Only the game's own GitHub Pages site may be opened; the page is bundled, but the allowlist keeps
   this handler from ever becoming a general "open any link" door. */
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
    [UIApplication.sharedApplication openURL:url options:@{} completionHandler:nil];
}

/* The page posts this from the Victory card (level 2 or later). Apple's HIG: ask after the player
   has had a good moment, never from a button, and the system itself caps how often it shows. This
   adds a once-per-app-version guard on top, stored as the last version prompted (UserDefaults, covered
   by the CA92.1 entry in PrivacyInfo.xcprivacy). */
- (void)requestReviewOncePerVersion {
    NSString *version=[NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleShortVersionString"]?:@"";
    NSUserDefaults *defaults=NSUserDefaults.standardUserDefaults;
    if ([[defaults stringForKey:@"pe_review_prompted_version"] isEqualToString:version]) return;
    UIWindowScene *scene=self.webView.window.windowScene;
    if (!scene || scene.activationState!=UISceneActivationStateForegroundActive) return;
    [defaults setObject:version forKey:@"pe_review_prompted_version"];
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"   /* deprecated in iOS 18; AppStore.requestReview is Swift-only */
    [SKStoreReviewController requestReviewInScene:scene];
#pragma clang diagnostic pop
    fprintf(stderr,"[native] requested review for %s\n",version.UTF8String); fflush(stderr);
}

- (void)webView:(WKWebView *)webView didFinishNavigation:(WKNavigation *)navigation {
    (void)navigation;
    [self pushThermalState];
    [webView evaluateJavaScript:@"JSON.stringify((()=>{const c=document.querySelector('canvas');return {title:document.title,canvas:!!c,width:c?.width||0,height:c?.height||0}})())"
               completionHandler:^(id result, NSError *error) {
        if (error) NSLog(@"OpenEmpire Mobile: page validation failed: %@",error.localizedDescription);
        else NSLog(@"OpenEmpire Mobile: page loaded %@",result);
    }];
}

- (void)webView:(WKWebView *)webView didFailNavigation:(WKNavigation *)navigation withError:(NSError *)error {
    (void)webView; (void)navigation;
    NSLog(@"OpenEmpire Mobile: navigation failed: %@",error.localizedDescription);
}

- (void)webView:(WKWebView *)webView didFailProvisionalNavigation:(WKNavigation *)navigation withError:(NSError *)error {
    (void)webView; (void)navigation;
    NSLog(@"OpenEmpire Mobile: provisional navigation failed: %@",error.localizedDescription);
}

/* iOS kills the web content process when it runs out of memory (a long Castle Age match decoded every unit frame it had
   drawn, 2026-10-19). Without this the game froze on a dead page; now it reloads to the title screen and says why. */
- (void)webViewWebContentProcessDidTerminate:(WKWebView *)webView {
    NSLog(@"OpenEmpire Mobile: web content process terminated (memory?), reloading");
    fprintf(stderr, "web content process terminated, reloading\n");
    [webView reload];
}

- (void)startInView:(UIView *)host {
    if (self.running || !host) return;

    self.muted=[NSUserDefaults.standardUserDefaults boolForKey:@"pe_muted"];
    WKWebViewConfiguration *configuration=[WKWebViewConfiguration new];
    configuration.allowsInlineMediaPlayback=YES;
    if (@available(iOS 10.0,*))
        configuration.mediaTypesRequiringUserActionForPlayback=WKAudiovisualMediaTypeNone;
    [configuration.userContentController addScriptMessageHandler:self name:@"oelog"];
    [configuration.userContentController addScriptMessageHandler:self name:@"openURL"];
    [configuration.userContentController addScriptMessageHandler:self name:@"requestReview"];
    [configuration.userContentController addScriptMessageHandler:self name:@"audioMute"];
#if OE_CLOUD_KVS
    [configuration.userContentController addScriptMessageHandlerWithReply:self contentWorld:WKContentWorld.pageWorld name:@"oecloud"];
#endif
#if DEBUG
    if ([self mpProbeRequested]) [configuration.userContentController addScriptMessageHandler:self name:@"oefile"];
#endif
    /* The app plays the intro film natively (see main.m); the page's own intro is for browsers. */
    NSString *injection=[NSString stringWithFormat:@"window.OE_NATIVE_INTRO=true;window.OE_MUTED=%@",
        self.muted?@"true":@"false"];
#if DEBUG
    if ([self mpProbeRequested]) injection=[injection stringByAppendingString:@";window.OE_MPPROBE=true"];
#endif
    [configuration.userContentController addUserScript:[[WKUserScript alloc] initWithSource:injection
        injectionTime:WKUserScriptInjectionTimeAtDocumentStart forMainFrameOnly:YES]];

    self.webView=[[WKWebView alloc] initWithFrame:host.bounds configuration:configuration];
    /* Thermal and low-power changes are pushed to the page (UNBUILT here: this host has no iOS toolchain). The JS guard makes an
       old bundle without thermal.js harmless: no PE_THERMAL means the page keeps its nominal default. */
    [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(thermalOrPowerChanged:) name:NSProcessInfoThermalStateDidChangeNotification object:nil];
    [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(thermalOrPowerChanged:) name:NSProcessInfoPowerStateDidChangeNotification object:nil];
#if DEBUG
    if (@available(iOS 16.4,*)) self.webView.inspectable=YES;   /* lets Safari's Web Inspector attach */
#endif
    self.webView.autoresizingMask=UIViewAutoresizingFlexibleWidth|UIViewAutoresizingFlexibleHeight;
    self.webView.opaque=NO;
    self.webView.backgroundColor=UIColor.blackColor;
    self.webView.scrollView.scrollEnabled=NO;
    self.webView.scrollView.contentInsetAdjustmentBehavior=UIScrollViewContentInsetAdjustmentNever;
    self.webView.allowsBackForwardNavigationGestures=NO;
    self.webView.navigationDelegate=self;
    [host insertSubview:self.webView atIndex:0];
#if OE_CLOUD_KVS
    __weak OEWebGame *weakSelf=self;
    self.cloudObserver=OECloudObserve(^(NSString *why){ [weakSelf.webView evaluateJavaScript:[NSString stringWithFormat:@"window.OE_CLOUD_NATIVE&&OE_CLOUD_NATIVE.changed&&OE_CLOUD_NATIVE.changed('%@')",why] completionHandler:nil]; });
#endif

    NSURL *url=[[NSBundle mainBundle] URLForResource:@"index" withExtension:@"html" subdirectory:@"open-empire-mobile"];
    if (url) {
        [self.webView loadFileURL:url allowingReadAccessToURL:url.URLByDeletingLastPathComponent];
    } else {
        NSString *html=@"<html><body style='background:#111;color:white;font:17px -apple-system;text-align:center;padding:40px'>Open Empire Mobile is missing its bundled index.html.</body></html>";
        [self.webView loadHTMLString:html baseURL:nil];
    }
    self.running=YES;
}

- (void)stop {
    if (!self.running) return;
    [NSNotificationCenter.defaultCenter removeObserver:self name:NSProcessInfoThermalStateDidChangeNotification object:nil];
    [NSNotificationCenter.defaultCenter removeObserver:self name:NSProcessInfoPowerStateDidChangeNotification object:nil];
#if OE_CLOUD_KVS
    if (self.cloudObserver) { [NSNotificationCenter.defaultCenter removeObserver:self.cloudObserver]; self.cloudObserver=nil; }
#endif
    self.webView.navigationDelegate=nil;
    [self.webView stopLoading];
    [self.webView removeFromSuperview];
    self.webView=nil;
    self.running=NO;
}

- (void)introFinished:(BOOL)skipped seconds:(double)seconds {
    NSString *js=[NSString stringWithFormat:@"window.OE_INTRO={skip:%d,t:%.1f};dispatchEvent(new Event('oe-intro-done'))",
                  skipped?1:0, isfinite(seconds)?seconds:0.0];
    [self.webView evaluateJavaScript:js completionHandler:nil];
}

/* Thermal / low-power reporting for the in-match banner (ios/WebGame/thermal.js, consumed by mpui.js poll).
   NSProcessInfo.thermalState is an integer: 0 nominal, 1 fair, 2 serious, 3 critical. UNBUILT: the Objective-C side of this
   change was never compiled or run (no iOS toolchain in this workspace); it follows the existing evaluateJavaScript pattern. */
- (void)pushThermalState {
    NSProcessInfo *pi=NSProcessInfo.processInfo;
    NSString *js=[NSString stringWithFormat:@"(function(){var t=window.PE_THERMAL;if(t&&t.set)t.set(%ld,%d)})()",
                  (long)pi.thermalState, pi.isLowPowerModeEnabled?1:0];
    [self.webView evaluateJavaScript:js completionHandler:nil];
}

- (void)thermalOrPowerChanged:(NSNotification *)note {
    (void)note;
    [self pushThermalState];
}

- (void)setActive:(BOOL)active {
    if (!self.running) return;
    if (active) [self.webView setNeedsLayout];
}

@end
