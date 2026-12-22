use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum);
my $out=shift or die 'output directory';
my @arms=qw(registered distant soft qualified writers shifted state);
my @prev=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth);
my $root="whole/results";
my $folder="$root/state-replay";
my $old=index_by("$root/distant-fit/paired.csv","issue");
sub hit {return 0+($_[0]>0 && $_[0]<=10)}
sub flag {return $_[0] ? 1 : 0}
sub chance {
    my ($pool,$good)=@_;
    return 0 unless $good;
    die unless $good<=$pool;
    my $none=1;
    for (0..min(10,$pool)-1) {
        return 1 if $pool-$_<$good;
        $none*=1-$good/($pool-$_);
    }
    return 1-$none;
}
sub save {
    my ($name,$fields,$data)=@_;
    open my $h,'>',"$out/$name.csv" or die $!;
    print $h join(',',@$fields),"\n";
    for my $r (@$data) {print $h join(',',@$r{@$fields}),"\n"}
    close $h or die $!;
}
my %seen;
die 'unexpected arguments' if @ARGV;
my @data;
my @totals;
my @parts=qw(candidates writers_active links labels marked touched both);
my @events=qw(with_writers only_receiver only_writer both_channels same_edit neither);
my @ceilings=qw(best_seven best_real writer_bound receiver_bound joint_bound list_path_bound);
my @effects=qw(soft_gain soft_loss type_gain type_loss writer_gain writer_loss newly_hit newly_lost);
my @prob=qw(random_all random_writers);
my @fields=(@parts,@events,@arms,@effects,@ceilings,@prob);
for my $w (@prev,'twentieth') {
    my $now=$w eq 'twentieth';
    my $pair=index_by("$folder/$w-paired.csv",'issue');
    my $graph=index_by("$root/$w/all-audit.csv",'issue');
    my $receipt=index_by("$folder/$w-receipts.csv",'issue');
    my %edits;
    my %ids;
    for my $e (rows("$folder/$w-edits.csv")) {
        my $k=$e->{issue};
        die $k unless $pair->{$k} && !$ids{$k}{$e->{id}}++;
        die $k unless $e->{id}>0 && $e->{id}<=$receipt->{$k}{pool};
        die $k if $e->{credit}>0 && !$e->{witnesses};
        push @{$edits{$k}},$e;
    }
    for my $k (sort keys %$pair) {
        my $r=$pair->{$k};
        my $c=delete $receipt->{$k};
        my @e=@{$edits{$k}||[]};
        die $k unless $c->{wave} eq $w && $c->{repo} eq $r->{repo} && !$seen{$k}++ && $r->{labels}==@e;
        die $k unless $now || $old->{$k}{group} eq $r->{group};
        my $hard=flag($r->{group}=~/^(?:difficult|distant|unreached)$/);
        my %x=(wave=>$w,issue=>$k,repo=>$r->{repo},difficult=>$hard,separate=>$r->{separate},
            family=>$now?'unchecked':$old->{$k}{family},candidates=>$c->{pool},writers_active=>$c->{writer_count},
            links=>$c->{witnesses},labels=>scalar @e,marked=>scalar grep {$_->{credit}>0} @e);
        $x{touched}=grep {$_->{receiver}>0} @e;
        my $audit=$graph->{$k};
        die "$k graph" unless $audit && $audit->{gold}==@e && $x{touched}==$audit->{deep_receiver_targets};
        die "$k short" unless $audit->{receiver_targets}==scalar grep {0<$_->{receiver} && $_->{receiver}<=24} @e;
        $x{both}=grep {$_->{receiver}>0 && $_->{credit}>0} @e;
        die $k unless $x{marked}==$r->{writer_count} && $x{marked}<=$x{writers_active} && $x{writers_active}<=$x{candidates};
        my ($a,$b)=map {flag($x{$_})} qw(touched marked);
        @x{@events}=($b,$a*(1-$b),$b*(1-$a),$a*$b,flag($x{both}), (1-$a)*(1-$b));
        for my $m (@arms) {
            my $rank=@e ? min(map {$_->{$m}} @e) : 0;
            die "$k $m" unless $rank==$r->{$m};
            $x{$m}=hit($rank);
        }
        for my $p ([qw(soft registered soft)],[qw(type soft qualified)],[qw(writer qualified state)],[qw(newly registered state)]) {
            my ($name,$left,$right)=@$p;
            $x{$name.'_'.($name eq 'newly'?'hit':'gain')}=flag($x{$right}>$x{$left});
            $x{$name.'_'.($name eq 'newly'?'lost':'loss')}=flag($x{$right}<$x{$left});
        }
        die $k if $x{writer_gain} && !$b;
        $x{best_seven}=flag(grep {$x{$_}} @arms);
        $x{best_real}=flag(grep {$x{$_}} grep {$_ ne 'shifted'} @arms);
        $x{writer_bound}=flag($b || $x{qualified});
        $x{receiver_bound}=flag($a || $x{qualified});
        $x{joint_bound}=flag($b || $a || $x{qualified});
        $x{list_path_bound}=flag($x{best_seven} || $a || $b);
        die $k if $x{state}>$x{writer_bound} || $x{joint_bound}>$x{list_path_bound};
        $x{random_all}=chance($x{candidates},$x{labels});
        $x{random_writers}=chance($x{writers_active},$x{marked});
        push @data,\%x;
    }
    die $w if keys %$receipt;
}
for my $tag (qw(history twentieth)) {
    my @base=grep {($_->{wave} eq 'twentieth') == ($tag eq 'twentieth')} @data;
    die $tag unless @base==($tag eq 'history'?228:39);
    for my $group (qw(all hard separate_hard state state_hard)) {
        next if $tag eq 'twentieth' && $group=~/^state/;
        my @p=grep {($group!~/hard$/ || $_->{difficult}) && ($group!~/^separate/ || $_->{separate}) &&
                    ($group!~/^state/ || $_->{family} eq 'state')} @base;
        next unless @p;
        my %repo=map {$_->{repo}=>1} @p;
        my %s=(cohort=>$tag,group=>$group,n=>scalar @p,projects=>scalar keys %repo,need=>int((4*@p+4)/5));
        for my $f (@fields) {$s{$f}=sum(map {$_->{$f}} @p)}
        die $group unless $s{n}==$s{only_receiver}+$s{only_writer}+$s{both_channels}+$s{neither};
        die $group unless $s{state}-$s{registered}==$s{soft_gain}-$s{soft_loss}+$s{type_gain}-$s{type_loss}+$s{writer_gain}-$s{writer_loss};
        push @totals,\%s;
    }
}
for my $r (@data,@totals) {for my $f (@prob) {$r->{$f}=sprintf('%.8f',$r->{$f})}}
save('writer-opportunities',[qw(wave issue repo difficult separate family),@fields],\@data);
save('writer-limits',[qw(cohort group n projects need),@fields],\@totals);
