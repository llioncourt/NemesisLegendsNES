set throttle off
set save_settings_on_exit false
set out $::env(CLASSIC_OUT)
set target $::env(CLASSIC_STAGE)
set frame 0
set mounted 0
set ended 0
set latest -32
set setup [open [file join $out events.tsv] w]
puts $setup "frame\tevent\tstage\tscroll\tvalue"
set video [open [file join $out windows.bin] wb]
fconfigure $video -translation binary
set things [open [file join $out actors.bin] wb]
fconfigure $things -translation binary
proc distance {} {expr {[debug read memory 0xe063]+256*[debug read memory 0xe064]}}
proc mark {which value} {
    puts $::setup "$::frame\t$which\t[debug read memory 0xe061]\t[distance]\t$value"
}
proc select_first {} {
    if {!$::mounted && $::frame>=200} {
        poke 0xe061 $::target
        set ::mounted 1
        mark selected $::target
    } elseif {$::mounted} {
        mark reload [debug read memory 0xe061]
        if {[debug read memory 0xe061]!=$::target} {set ::ended 1}
    }
}
debug breakpoint create -address 0x414b -condition {[debug read memory 0x414b]==0xcd && [debug read memory 0x414e]==0x21} -command {select_first}
debug breakpoint create -address 0x49e9 -condition {$::mounted} -command {mark sound [reg A]}
# Retorno das duas rotinas de dano pelo RET fixo de 418E.
debug breakpoint create -address 0x9b7b -condition {$::mounted && [debug read memory 0x9b7b]==0x21 && [debug read memory 0x9b7d]==0xe2 && [debug read memory 0x9b80]==0xf8} -command {mark damage 0x9b7b; reg PC 0x418e}
debug breakpoint create -address 0x73e8 -condition {$::mounted && [debug read memory 0x73e8]==0x21 && [debug read memory 0x73e9]==1 && [debug read memory 0x73eb]==0x22} -command {mark damage 0x73e8; reg PC 0x418e}
debug breakpoint create -address 0x6fb9 -condition {$::mounted && [debug read memory 0x6fb9]==0x32} -command {mark branch [reg A]}
debug breakpoint create -address 0x6fe0 -condition {$::mounted && [debug read memory 0x6fe0]==0x77} -command {mark advance [reg A]}
proc store {name bytes} {
    set fp [open [file join $::out $name] wb]
    fconfigure $fp -translation binary
    puts -nonewline $fp $bytes
    close $fp
}
proc capture {} {
    global frame mounted latest target
    set s [debug read memory 0xe061]
    set x [distance]
    if {$s!=$target || $x>2048} {return}
    set nt [expr {([debug read {VDP regs} 2]&15)*1024}]
    puts -nonewline $::video [binary format iss $frame $x $nt][debug read_block VRAM $nt 768]
    puts -nonewline $::things [binary format is $frame $x][debug read_block memory 0xe300 2304]
    if {$x>=$latest+32} {
        set latest $x
        set tag [format "%05d" $frame]
        store "$tag.vram" [debug read_block VRAM 0 16384]
        store "$tag.vdp" [debug read_block {VDP regs} 0 8]
        mark keyframe $x
    }
}
proc tick {} {
    global frame mounted setup video things
    incr frame
    if {$frame in {270 400}} {keymatrixdown 0 2; keymatrixdown 8 1}
    if {$frame in {276 406}} {keymatrixup 0 2; keymatrixup 8 1}
    if {$frame>420 && $frame%8==0} {keymatrixdown 8 1}
    if {$frame>420 && $frame%8==4} {keymatrixup 8 1}
    if {$mounted} {
        if {$frame%16==0} {capture}
    }
    if {$::ended || $frame>=19500} {
        mark end $::ended
        close $video
        close $things
        close $setup
        store complete.txt $frame
        exit
    }
    after frame guarded
}
proc guarded {} {
    if {[catch {tick} error]} {store error.txt "$error\n$::errorInfo"; exit}
}
after frame guarded
