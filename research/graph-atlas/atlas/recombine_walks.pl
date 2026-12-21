use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ConsistentWalk qw(search);
use Time::HiRes qw(usleep);

my ($dest)=@ARGV;
my $root='whole/results/original-witness';
my $paths=index_by("$root/paths.csv.gz",qw(issue method_id mode));
my $cases=index_by("$root/cases.csv",'issue');
die 'complete intake only' unless keys(%$paths)==1944 && keys(%$cases)==271;
my (%edges,%owners,%roots,%ids);
my %expr=map { $_=>1 } qw(read write op literal local call);
open my $h,'-|','gzip','-dc',"$root/steps.csv.gz" or die $!;
chomp(my $head=<$h>);
my @cols=split /,/,$head;
my ($last,$node,$rel,$index);
my $n=0;
while (<$h>) {
    chomp;
    my @row=split /,/,$_,-1;
    die 'step width' unless @row==@cols;
    my %r;
    @r{@cols}=@row;
    my $k=$r{issue};
    my $v=$r{id};
    my $route=join('/',@r{qw(issue method_id mode rule)});
    if (!$r{step}) {
        die 'incomplete' if $rel;
        $index=0;
    } else {
        die "segment $route" unless $route eq $last && $r{step}==++$index && $rel;
        $edges{$k}{$v}{"$node/$rel"}=1;
    }
    $roots{$k}{$v}=1 if $r{root};
    $owners{$k}{$v}=$r{owner} if $expr{$r{op}};
    ($last,$node,$rel)=($route,$v,$r{edge});
    usleep 80000 unless ++$n%1200;
}
close $h or die $!;
die "step count" if $rel || $n!=44131;
for my $p (values %$paths) {
    $ids{$p->{issue}}{$p->{method_id}}=1;
}
open my $out,'>',$dest or die $!;
print $out "issue,method_id,mode,baseline,cross,retained,repeated,route\n";
my %report;
my @fields=qw(eligible reached cross passed retained rescued tied longer repeated);
for my $k (sort keys %$cases) {
    my $c=$cases->{$k};
    my @methods=sort {$a<=>$b} keys %{$ids{$k}};
    die "edits $k" unless @methods==$c->{gold};
    my %rev;
    for my $to (keys %{$edges{$k}}) {
        $rev{$to}=[map { [split m{/},$_] } sort keys %{$edges{$k}{$to}}];
    }
    for my $mode (qw(values receiver)) {
        my @args=($roots{$k}//{},\%rev,$owners{$k}//{},$mode eq 'values');
        my $base=search(@args,0,24);
        my $clean=search(@args,1,24);
        for my $m (@methods) {
            my $p=delete $paths->{"$k/$m/$mode"} or die $k;
            next if $p->{status} eq 'direct_root';
            my $d=$p->{distance};
            my ($dist,$repeat,$route)=@{$clean->{$m}//[-1,0,'']};
            my $cross=$p->{different_site}>0?1:0;
            die "$k $m replay" unless ($base->{$m}?$base->{$m}[0]:-1)==$d;
            die 'improved unrestricted' if $dist>0 && ($d<0 || $dist<$d);
            die 'lost clean' if !$cross && $dist!=$d;
            die 'control' if $p->{same_site} || $p->{ambiguous_site};
            print $out join(',',$k,$m,$mode,$d,$cross,$dist,$repeat,$route),"\n";
            my %flags=(eligible=>1,reached=>$d>0,cross=>$cross,passed=>$d>0 && !$cross,
                retained=>$dist>0,rescued=>$cross && $dist>0,tied=>$cross && $dist==$d,
                longer=>$cross && $dist>$d,repeated=>$repeat);
            for my $g ('all','strict','trace_free') {
                next unless $g eq 'all' || $c->{$g};
                for my $f (grep { $flags{$_} } @fields) {
                    $report{"$g,$mode"}{$f}{reports}{$k}=1;
                    $report{"$g,$mode"}{$f}{edits}{"$k/$m"}=1;
                }
            }
        }
    }
    usleep 8000;
}
close $out or die $!;
die 'unused paths' if keys %$paths;
print join(',',qw(group mode unit),@fields,'new_only'),"\n";
for my $row (sort keys %report) {
    for my $unit (qw(reports edits)) {
        my $new=grep { !$report{$row}{passed}{$unit}{$_} } keys %{$report{$row}{retained}{$unit}};
        print join(',',$row,$unit,(map {scalar keys %{$report{$row}{$_}{$unit}}} @fields),$new),"\n";
    }
}
