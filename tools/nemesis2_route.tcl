set throttle off
set save_settings_on_exit false
set out $::env(N2_OUT)
set target $::env(N2_ROOM)
set f 0
set mounted 0
set first 0
set terminal 0
set guard $::env(N2_GUARD)
set last -40
set shots 0
proc record_file {name value} {
    set fh [open [file join $::out $name] wb];fconfigure $fh -translation binary
    puts -nonewline $fh $value;close $fh
}
proc scroll {} {expr {[peek 0xe203]+256*[peek 0xe204]}}
set log [open [file join $out fluxo.tsv] w];fconfigure $log -buffering line
puts $log "frame\tkind\tstage\tdirection_counter\tscroll\tvalue"
proc mark {kind val} {puts $::log "$::f\t$kind\t[peek 0xe201]\t[peek 0xe20a]\t[scroll]\t$val"}
proc select_room {} {
    mark entrada [peek 0xe1c2]
    if {!$::mounted && $::f>300} {
        poke 0xe201 $::target
        set ::mounted 1;set ::first $::f;mark selecao $::target
    } elseif {$::mounted} {mark recarga [peek 0xe201]}
}
debug breakpoint create -address 0x6128 -condition {[peek 0x6128]==0xcd && [peek 0x6129]==0x96 && [peek 0x612a]==0x43} -command select_room
debug breakpoint create -address 0x7c59 -condition {[peek 0x7c59]==0x21 && [peek 0x7c5a]==0x0a} -command {if {$::mounted} {mark proxima [reg A]}}
debug breakpoint create -address 0x7cd0 -condition {[peek 0x7cd0]==0x0a && [peek 0x7cd1]==0x21} -command {
    if {$::mounted && [peek 0xe201]==$::target} {
        set cmd [peek [reg BC]]
        if {![info exists ::old_cmd] || $cmd!=$::old_cmd} {mark musica $cmd;set ::old_cmd $cmd}
    }
}
set names [open [file join $out janelas.bin] wb];fconfigure $names -translation binary
proc sample {} {
    set r [debug read_block {VDP regs} 0 8]
    set nt [expr {([debug read {VDP regs} 2]&15)*1024}]
    set px [scroll]
    puts -nonewline $::names [binary format iss $::f $px $nt][debug read_block VRAM $nt 768]
    if {$::shots==0 || $px>=$::last+24} {
        set tag [format "%05d" $::f]
        record_file "$tag.vram" [debug read_block VRAM 0 16384]
        record_file "$tag.vdp" $r
        record_file "$tag.ram" [debug read_block memory 0xe000 4096]
        set ::last $px;incr ::shots;mark imagem $tag
    }
}
proc step_n2 {} {
    incr ::f
    if {$::f>350 && $::f%24==0} {keymatrixdown 8 1;keymatrixdown 0 2}
    if {$::f>350 && $::f%24==4} {keymatrixup 8 1;keymatrixup 0 2}
    if {$::mounted && $::guard && [peek 0xe201]==$::target && [peek 0xe400]>0 && [peek 0xe400]<128} {
        poke 0xe400 2
        poke 0xe401 15
    }
    if {$::mounted && $::f>$::first+65} {
        if {[peek 0xe201]!=$::target} {set ::terminal 1;mark saida [peek 0xe201]}
        if {!$::terminal && $::f%16==0} {sample}
    }
    if {$::terminal || ($::mounted && $::f>$::first+($::guard?26000:8500)) || $::f>=($::guard?32000:14500)} {
        mark fim $::shots;close $::log;close $::names;record_file fim.txt $::f;exit
    }
    after frame protected_n2
}
proc protected_n2 {} {if {[catch {step_n2} e]} {record_file erro.txt "$e\n$::errorInfo";exit}}
after frame protected_n2
