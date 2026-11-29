set throttle off
set save_settings_on_exit false
set frame 0
set target $::env(CLASSIC_STAGE)
set mounted 0
set ending 0
set wave 0
set serial 0
set request 0
set trace [open [file join $::env(CLASSIC_OUT) trace.tsv] w]
puts $trace "event\tframe\tstage\tscroll\tserial\tgroup_id\ttype\tx\ty\tcaller\tix\tparam"
proc dist {} {expr {[peek 0xe063]+256*[peek 0xe064]}}
proc stack_word {} {set a [reg SP];expr {[peek $a]+256*[peek [expr {($a+1)&65535}]]}}
proc line {event seq group kind x y caller ix param} {
 puts $::trace [join [list $event $::frame [peek 0xe061] [dist] $seq $group $kind $x $y $caller $ix $param] "\t"]
}
proc select_wave_stage {} {
 if {!$::mounted && $::frame>=200} {poke 0xe061 $::target;set ::mounted 1}
 if {$::mounted && [peek 0xe061]!=$::target} {set ::ending 1}
}
debug breakpoint create -address 0x414b -condition {[peek 0x414b]==0xcd && [peek 0x414e]==0x21} -command {select_wave_stage}
debug breakpoint create -address 0x9b7b -condition {$::mounted && [peek 0x9b7b]==0x21 && [peek 0x9b7d]==0xe2 && [peek 0x9b80]==0xf8} -command {reg PC 0x418e}
debug breakpoint create -address 0x73e8 -condition {$::mounted && [peek 0x73e8]==0x21 && [peek 0x73e9]==1 && [peek 0x73eb]==0x22} -command {reg PC 0x418e}
proc group_start {} {
 incr ::wave
 line group 0 $::wave [peek 0xe163] 240 [peek 0xe165] 0xa57d [reg HL] [peek 0xe162]
}
proc enter_spawn {} {
 incr ::serial
 set entry [stack_word]
 set grp [expr {$entry==0xa4f8 ? $::wave : 0}]
 set ::request [list $::serial $grp [reg A] [reg D] [reg E] $entry 0 [reg C]]
 line request {*}$::request
}
proc accepted {} {
 if {[llength $::request]!=8} {return}
 set ix [reg IX]
 if {[peek $ix]!=[lindex $::request 2]} {return}
 line birth {*}[lreplace $::request 6 6 $ix]
 set ::request {}
}
debug breakpoint create -address 0xa57d -condition {$::mounted && [peek 0xa57b]==0x2c && [peek 0xa57d]==0xc9} -command {group_start}
debug breakpoint create -address 0x6a72 -condition {$::mounted && [peek 0xe061]==$::target} -command {enter_spawn}
debug breakpoint create -address 0x6b43 -condition {$::mounted && [peek 0xe061]==$::target} -command {accepted}
proc tick {} {
 incr ::frame
 if {$::frame in {270 400}} {keymatrixdown 0 2; keymatrixdown 8 1}
 if {$::frame in {276 406}} {keymatrixup 0 2; keymatrixup 8 1}
 if {$::frame>420 && $::frame%8==0} {keymatrixdown 8 1}
 if {$::frame>420 && $::frame%8==4} {keymatrixup 8 1}
 if {$::ending || $::frame>=19500} {line end 0 0 0 0 0 0 0 $::ending;close $::trace;exit}
 after frame tick
}
after frame tick
