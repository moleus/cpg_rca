use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);

my @panels=qw(seventeenth eighteenth nineteenth twentieth);
my %model;
@model{@panels}=qw(union isolated mass_agreement distant);
my $paths=index_by('whole/results/pm-frames/edits.csv',qw(issue id));
my $depth=index_by('results/remote-depth.csv','issue');
my $removed=index_by('results/enclosing-sensitivity-edits.csv',qw(issue model));
my $older=index_by('results/nineteenth-edits.csv',qw(issue id));
my $roles=index_by('results/eighteenth-roles.csv',qw(issue id));
my %nested;
for my $r (rows('results/enclosing.csv')) {
    next unless $r->{wave} eq 'nineteenth' && $r->{classification} eq 'enclosing_only';
    $nested{$r->{issue}}{"$r->{path}:$r->{start}-$r->{end} $r->{method}"}=1;
}
my @edits;
my @cases;
my %seen;
my %owner;

sub nearest {
    my @finite=grep {$_>0} @_;
    return @finite?min(@finite):-1;
}

for my $w (@panels) {
    my $base="whole/results/$w";
    my $early=$w eq 'seventeenth' || $w eq 'eighteenth';
    my $m=$model{$w};
    my $audit=index_by("$base/all-audit.csv",'issue');
    my $e=index_by("$base/eligibility.csv",'issue');
    my $cases=index_by("$base/evaluation/cases.csv",'issue');
    my $folder=$w eq 'seventeenth'?'sensitivity':'evaluation';
    my $labels=index_by("$base/$folder/edits.csv",qw(issue id));
    my %by;
    push @{$by{$_->{issue}}},$_ for values %$labels;
    for my $k (sort keys %$audit) {
        my $audit_row=$audit->{$k};
        my $mask=$e->{$k};
        die "$k mask" unless $mask->{primary}==$audit_row->{primary};
        next unless $mask->{primary};
        my $result=$cases->{$k};
        next if $w eq 'nineteenth' && $result->{family} ne 'separate';
        next if $w eq 'twentieth' && !$result->{audited};
        my $r=$audit_row->{repo};
        $owner{$r}//=$w;
        die "$k selection" if $seen{$k}++ || $owner{$r} ne $w || $result->{repo} ne $r ||
            $audit_row->{scope} ne 'remote' || !$audit_row->{strict} || !$audit_row->{clean} || $audit_row->{frame_gold};
        die "$k candidate pool" unless $audit_row->{declarations}+$audit_row->{unmatched}==$audit_row->{pool} && $audit_row->{pool}==$result->{pool};
        for my $f (qw(gold target_file declared_targets target_expr mapped)) {
            die "$k $f" unless $audit_row->{$f}==$result->{gold};
        }
        my @raw=sort {$a->{id}<=>$b->{id}} @{$by{$k}};
        die "$k labels" unless @raw==$audit_row->{gold};
        my @direct;
        for my $item (@raw) {
            my $id=$item->{id};
            my $key="$k/$id";
            my ($calls,$data,$stack,$role);
            if ($early) {
                my $p=$paths->{$key};
                die $key unless $p->{wave} eq $w && $p->{primary} && !$p->{log_method_before} && !$p->{stack_method_before};
                ($calls,$data,$stack)=@$p{qw(deep_bothcall_before deep_receiver_before stack_only_before)};
                $role=$w eq 'seventeenth'?$item->{role}:$roles->{$key}{role};
            } else {
                die "$key root" if $item->{role};
                ($calls,$data,$stack)=@$item{qw(deep_bothcall deep_receiver stack_only)};
                $role='ungraded';
            }
            die "$key rank" if grep {$_<1 || $_>$audit_row->{pool}} @$item{'registered',$m};
            if ($w eq 'nineteenth' && exists $removed->{"$k/registered"} && $removed->{"$k/registered"}{removed}==$id) {
                die $k unless $nested{$k}{$older->{$key}{method}} &&
                    $removed->{"$k/agreement"}{removed}==$id;
                next;
            }
            push @direct,{wave=>$w,issue=>$k,repo=>$r,id=>$id,calls=>$calls,data=>$data,stack=>$stack,role=>$role,
                registered=>$item->{registered},policy=>$m,rank=>$item->{$m}};
        }
        die "$k empty" unless @direct;
        for my $arm ('registered',$m) {
            die "$k $arm rank" unless min(map {$_->{$arm}} @raw)==$result->{$arm};
        }
        my $calls=nearest(map {$_->{calls}} @direct);
        my $data=nearest(map {$_->{data}} @direct);
        my $stack=nearest(map {$_->{stack}} @direct);
        my $registered=min(map {$_->{registered}} @direct);
        my $rank=min(map {$_->{rank}} @direct);
        my $difficult=0+($calls<0 || $calls>=3);
        my $pruned=@raw-@direct;
        my $old=$audit_row->{retrieved};
        if ($pruned) {
            die "$k sensitivity" unless $pruned==1 && !$difficult && !$audit_row->{hard_targets} &&
                $rank==$removed->{"$k/agreement"}{direct} && $registered==$removed->{"$k/registered"}{direct};
            $old-=$older->{"$k/".$removed->{"$k/registered"}{removed}}{retrieved};
        }
        if ($early) {
            my $p=$depth->{$k};
            die "$k depth" unless $p->{call_before}==$calls && $p->{far_before}==$difficult && $p->{rank}==$rank;
        } elsif ($w eq 'nineteenth') {
            die "$k depth" unless $calls==$result->{call_distance};
        } else {
            die "$k depth" unless $calls==$result->{deep_bothcall} && $difficult==$result->{panel};
        }
        my $nr=grep {$_->{data}>0} @direct;
        die "$k coverage" unless $nr+$pruned==$audit_row->{deep_receiver_targets} &&
            scalar(grep {$_->{calls}>0} @direct)==$audit_row->{deep_bothcall_targets};
        my %flags;
        for my $target (@direct) {
            $target->{difficult}=$difficult;
            my $hit=$target->{rank}<=10;
            my $seen=$target->{data}>0 && $target->{data}<=24;
            $flags{path}++ if $seen;
            $flags{same}++ if $seen && $hit;
            $flags{stack_same}++ if $hit && $target->{stack}>0 && $target->{stack}<=24;
            $flags{review_hit}++ if $hit && $target->{role} eq 'behavior';
            $flags{other_hit}++ if $hit && $target->{role} ne 'ungraded' && $target->{role} ne 'behavior';
        }
        push @edits,@direct;
        push @cases,{wave=>$w,issue=>$k,repo=>$r,difficult=>$difficult,labels=>scalar @direct,
            parsed=>$audit_row->{parsed},methods=>$audit_row->{declarations},pool=>$audit_row->{pool},
            old=>$old,hard=>$audit_row->{hard_targets},calls=>$calls,data=>$data,stack=>$stack,
            outside=>$audit_row->{outside},registered=>$registered,policy=>$m,rank=>$rank,
            reported=>$result->{$m},hit=>0+($rank<=10),base_hit=>0+($registered<=10),
            map {$_=>0+!!$flags{$_}} qw(path same stack_same review_hit other_hit)};
    }
}
sub emit {
    my ($data,@fields)=@_;
    print join(',',@fields),"\n";
    for my $r (@$data) {
        print join(',',@$r{@fields}),"\n";
    }
}
if (!@ARGV) {
    emit(\@cases,qw(wave issue repo difficult outside parsed methods pool labels old hard calls data stack registered policy rank reported base_hit hit path same stack_same review_hit other_hit));
} elsif (@ARGV==1 && $ARGV[0] eq 'edits') {
    emit(\@edits,qw(wave issue repo difficult id role calls data stack registered policy rank));
} else {
    die 'unknown mode';
}
