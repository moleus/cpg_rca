use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
require "$FindBin::Bin/transfer_edges.pl";

sub crossing {
    my ($path,$id)=@_;
    die 'empty or wrong owner' unless @$path && $path->[0]{owner}==$id && $id>0;
    my $i=1;
    ++$i while $i<@$path && $path->[$i]{owner}==$id;
    my $j=$i;
    ++$j while $j<@$path && (!$path->[$j]{owner} || $path->[$j]{owner}==$id);
    die 'no other owner' if $j==@$path;
    my ($u,$v)=@$path[$j-1,$j];
    my $edge=$u->{edge};
    my $via=$path->[$i-1]{edge};
    my ($channel,$binding);
    if ($edge eq 'argument') {
        die 'invocation' unless $v->{op} eq 'parameter' && $u->{argument_site}>0 && $u->{parallels}==1;
        ($channel,$binding)=('argument',$u->{argument_site});
    } elsif ($edge eq 'return') {
        die 'result' unless $u->{op} eq 'result' && $v->{op} eq 'call' && $v->{call} eq 'source';
        ($channel,$binding)=('return',$v->{id});
    } elsif ($edge eq 'use' || $edge eq 'load') {
        my $start=$j-($edge eq 'use' ? 1 : 2);
        die 'missing write' if $start<0;
        ($channel,$binding)=binding($path,$start);
        die 'binding kind' unless $channel=~/^(instance|static|local)$/;
    } else {
        die "unknown entry $edge";
    }
    return ($i-1,$via,$j,$v->{owner},$channel,$binding);
}

sub main_exit {
    my $root='whole/results/original-witness';
    my @id=qw(issue method_id mode);
    my $pairs=index_by('results/witness-contact.csv',@id,'rule');
    my (%steps,%seen,%count);
    for my $s (rows("$root/steps.csv.gz")) {
        next unless $s->{rule} eq 'shortest';
        my $key=join '/',@$s{@id};
        my $p=$steps{$key}//=[];
        die "step $key" unless $s->{step}==@$p;
        push @$p,$s;
    }
    print join(',',@id,qw(strict trace_free status steps exit_step exit_edge entry_step owner channel site_or_decl local parameter instance static unbound compatible assessed first_old any_old log_sink frame_line callee_match control receiver unresolved)),"\n";
    for my $r (rows("$root/paths.csv.gz")) {
        my $key=join '/',@$r{@id};
        my $p=delete($steps{$key})//[];
        my $c=delete $pairs->{"$key/shortest"};
        die $key if $seen{$key}++ || @$p!=$r->{distance}+1 || !$c || $c->{status} ne $r->{status} ||
            $c->{steps}!=$r->{distance} || $c->{cross}!=$r->{different_site} || $c->{ambiguous}!=$r->{ambiguous_site};
        ++$count{$r->{mode}}{$r->{status}};
        my @row=(@$r{@id},@$r{qw(strict trace_free status distance)});
        if ($r->{status} ne 'reached') {
            print join(',',@row,('')x21),"\n";
            next;
        }
        die "$key endpoints" unless $r->{role} eq 'none' && $p->[0]{id}==$r->{start} && $p->[-1]{id}==$r->{end} && $p->[-1]{root};
        my @entry=crossing($p,$r->{method_id});
        my @touch=map {0+!!$r->{$_}} qw(touch_local touch_parameter touch_instance touch_static unbound);
        my @shape=map {0+!!$r->{$_}} qw(control receiver unresolvedReceiver);
        print join(',',@row,@entry,@touch,0+!($c->{cross}||$c->{ambiguous}),
            @$c{qw(assessed first_old any_old log_sink frame_line callee_match)},@shape),"\n";
    }
    die 'unconsumed evidence' if keys %steps || grep {m{/shortest$}} keys %$pairs;
    for my $mode (qw(receiver values)) {
        my $c=$count{$mode};
        die $mode unless $c->{direct_root}==122 && $c->{reached}+$c->{unreached}==850 && keys(%$c)==3;
    }
}
sub summarize_exit {
    my (%table,%groups);
    my @tests=qw(all reached bound_no_static local_or_param_no_field compatible changed field_free observed adjacent);
    my @channels=qw(any argument return instance static local);
    for my $r (rows('results/first-exit.csv')) {
        my ($q,$mode,$status,$channel)=@$r{qw(issue mode status channel)};
        my $bound=$status eq 'reached' && !$r->{unbound} && !$r->{static};
        my $clear=$bound && !$r->{instance};
        my $ok=$status eq 'reached' && $r->{compatible};
        my $old=$ok && $r->{assessed} && $r->{first_old};
        my $obs=$old && $clear && ($r->{log_sink} || $r->{frame_line});
        my @keep=(1,$status eq 'reached',$bound,$clear && ($r->{local} || $r->{parameter}),
            $ok,$old,$old && $clear,$obs,$obs && $r->{callee_match});
        for my $g ('all',grep {$r->{$_}} qw(strict trace_free)) {
            $groups{"$g,$mode"}=1;
            next if $status eq 'direct_root';
            for my $x ('any',($channel ? ($channel) : ())) {
                for my $i (0..$#tests) {
                    next unless $keep[$i];
                    next if !$i && $x ne 'any';
                    ++$table{"$g,$mode,$x,$tests[$i]"}{$q};
                }
            }
        }
    }
    print "group,mode,channel,check,reports,edits\n";
    for my $key (sort keys %groups) {
        for my $channel (@channels) {
            for my $check (@tests) {
                next if $check eq 'all' && $channel ne 'any';
                my $name="$key,$channel,$check";
                my $cases=delete($table{$name})//{};
                my $n=0;
                $n+=$_ for values %$cases;
                print join(',',$name,scalar(keys %$cases),$n),"\n";
            }
        }
    }
    die 'unknown channel' if keys %table;
}
unless (caller) {
    die 'usage: first_exit.pl [--summary]' if @ARGV && (@ARGV!=1 || $ARGV[0] ne '--summary');
    @ARGV ? summarize_exit() : main_exit();
}
1;
