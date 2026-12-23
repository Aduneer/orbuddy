// Buddy.app: starts the brain (brain/buddy_brain.py) and ends with it. macOS asks for the microphone
// in the name of the app that started a program, so this has to be an app, not a script.
// Built and signed for this machine only ("ad hoc") by mac/build.sh.
#import <Cocoa/Cocoa.h>

@interface Boss : NSObject <NSApplicationDelegate>
@property(strong) NSTask *brain;
@end

@implementation Boss
- (void)sorry:(NSString *)why {
    [NSApp activateIgnoringOtherApps:YES];
    NSAlert *a = [NSAlert new];
    a.messageText = @"Buddy can't start";
    a.informativeText = why;
    [a runModal];
    [NSApp terminate:nil];
}
- (void)applicationDidFinishLaunching:(NSNotification *)n {
    NSString *at = [NSHomeDirectory() stringByAppendingPathComponent:@".buddy/app.txt"];
    NSString *dir = [[NSString stringWithContentsOfFile:at encoding:NSUTF8StringEncoding error:nil]
        stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    NSString *brain = [dir stringByAppendingPathComponent:@"brain"];
    NSString *python = [brain stringByAppendingPathComponent:@".venv/bin/python"];
    if (!dir.length || ![NSFileManager.defaultManager isExecutableFileAtPath:python])
        return [self sorry:@"Its folder was moved or deleted. Open \"Start Buddy.command\" in the Buddy folder once, and this works again."];
    self.brain = [NSTask new];
    self.brain.executableURL = [NSURL fileURLWithPath:python];
    self.brain.arguments = @[ @"buddy_brain.py" ];
    self.brain.currentDirectoryURL = [NSURL fileURLWithPath:brain];
    self.brain.standardOutput = NSFileHandle.fileHandleWithNullDevice;
    NSString *log = [brain stringByAppendingPathComponent:@"start.log"];
    [NSFileManager.defaultManager createFileAtPath:log contents:nil attributes:nil];
    self.brain.standardError = [NSFileHandle fileHandleForWritingAtPath:log] ?: NSFileHandle.fileHandleWithNullDevice;
    self.brain.terminationHandler = ^(NSTask *t) { dispatch_async(dispatch_get_main_queue(), ^{ [NSApp terminate:nil]; }); };
    NSError *e = nil;
    if (![self.brain launchAndReturnError:&e]) [self sorry:e.localizedDescription];
}
- (BOOL)applicationShouldHandleReopen:(NSApplication *)a hasVisibleWindows:(BOOL)v {
    [NSDistributedNotificationCenter.defaultCenter postNotificationName:@"com.orbuddy.open" object:nil userInfo:nil deliverImmediately:YES];
    return NO;
}
- (void)applicationWillTerminate:(NSNotification *)n {
    if (self.brain.running) [self.brain terminate];
}
@end

int main(void) {
    @autoreleasepool {
        NSApplication *app = NSApplication.sharedApplication;
        app.activationPolicy = NSApplicationActivationPolicyAccessory;
        Boss *boss = [Boss new];
        app.delegate = boss;
        [app run];
    }
    return 0;
}
