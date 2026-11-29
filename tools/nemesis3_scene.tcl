source $::env(MAIN_SCRIPT)
set ::sample [open [file join $::env(VRAM_SALIDA) frames.bin] wb]
fconfigure $::sample -translation binary
set ::events [open [file join $::env(VRAM_SALIDA) events.tsv] w]
fconfigure $::events -buffering line
puts $::events "frame\tstate\tstep\tstage\tscroll\tboss\tPC"
set ::nf 0
set ::visited 0
set ::prev {}
proc aim {boss} {
    if {!$::env(SCENE_AIM)} {return}
    set shipY [peek 0xe604]
    if {!$boss} {
        set wanted [expr {$::nf%150<75 ? 140 : 44}]
    } else {
        set base [expr {([debug read {VDP regs} 2]&15)*1024}]
        binary scan [debug read_block VRAM $base 704] c* names
        set sum 0
        set n 0
        set left [expr {([peek 0xe606]>>3)+3}]
        if {$left>28} {set left 28}
        for {set y 0} {$y<22} {incr y} {
            for {set x $left} {$x<32} {incr x} {
                set v [lindex $names [expr {$y*32+$x}]]
                if {$v ni {0 30 31}} {incr n; incr sum $y}
            }
        }
        set wanted [expr {$n>=4 ? ($sum*8/$n+3) : 85}]
    }
    if {$shipY<$wanted-2} {keymatrixup 8 0x20; keymatrixdown 8 0x40} elseif {$shipY>$wanted+2} {keymatrixup 8 0x40; keymatrixdown 8 0x20} else {keymatrixup 8 0x20; keymatrixup 8 0x40}
}
proc scene_watch {} {
    incr ::nf
    set state [peek 0xe300]
    set step [peek 0xe301]
    set cat [peek 0xe361]
    set pos [expr {[peek 0xe363]+256*[peek 0xe364]}]
    set boss [peek 0xe440]
    if {$state==5 && $cat==$::env(TARGET_STAGE) && $::nf%4==0} {aim $boss}
    set key [list $state $step $cat $boss]
    if {$key ne $::prev || $::nf%240==0} {
        puts $::events "$::nf\t$state\t$step\t$cat\t$pos\t$boss\t[reg PC]"
        set ::prev $key
    }
    if {$cat==$::env(TARGET_STAGE) && $state==5} {
        set ::visited 1
        if {$::nf%16==0} {
            puts -nonewline $::sample [binary format isscc $::nf $pos $cat $state $boss][debug read_block {VDP regs} 0 8][debug read_block VRAM 0 16384]
        }
    }
    if {($::visited && $cat!=$::env(TARGET_STAGE) && $cat!=0) || $::nf>=$::env(SCENE_LIMIT)} {
        set end [open [file join $::env(VRAM_SALIDA) finish.txt] w]; puts $end $::nf; close $end
        close $::events
        close $::sample
        exit
    }
    after frame checked_scene
}
proc checked_scene {} {
    if {[catch {scene_watch} message]} {
        set e [open [file join $::env(VRAM_SALIDA) error.txt] w]
        puts $e $::errorInfo
        close $e
        exit
    }
}
after frame checked_scene
