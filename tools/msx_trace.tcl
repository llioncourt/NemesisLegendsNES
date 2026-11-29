set throttle off
set save_settings_on_exit false
set frame_no 0
set audio [open [file join $out psg.bin] wb]
fconfigure $audio -translation binary
proc putbin {name bytes} {
    set ch [open [file join $::out $name] wb]
    fconfigure $ch -translation binary
    puts -nonewline $ch $bytes
    close $ch
}
proc snap {} {
    global frame_no out
    set tag [format "f%06d" $frame_no]
    foreach {name length ext} {VRAM 16384 vram {VDP regs} 8 vdp memory 65536 ram} {
        putbin "$tag.$ext" [debug read_block $name 0 $length]
    }
    catch {screenshot -raw [file join $out "$tag.png"]}
}
proc tick {} {
    global frame_no frames audio
    incr frame_no
    puts -nonewline $audio [debug read_block {PSG regs} 0 16]
    if {$frame_no == 1 || $frame_no % 120 == 0} { snap }
    if {$frame_no in {270 400}} { keymatrixdown 0 2; keymatrixdown 8 1 }
    if {$frame_no in {276 406}} { keymatrixup 0 2; keymatrixup 8 1 }
    if {$frame_no > 420} {
        if {$frame_no % 8 == 0} { keymatrixdown 8 1 }
        if {$frame_no % 8 == 4} { keymatrixup 8 1 }
    }
    if {$frame_no >= $frames} {
        close $audio
        putbin frames.txt $frame_no
        exit
    }
    after frame guarded
}
proc guarded {} {
    if {[catch {tick} err]} { putbin error.txt "$err\n$::errorInfo"; exit }
}
putbin devices.txt [debug list]
after frame guarded
