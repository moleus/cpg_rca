use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);

my @historical=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth);
my @recent=qw(seventeenth eighteenth nineteenth twentieth);
my @witness=(@historical[4..7],@recent);
my $writer=index_by("results/writer-opportunities.csv",qw(wave issue));
my $panel=index_by("results/panel-routes.csv",qw(wave issue));
my %groups;
my @metrics=qw(labels within beyond absent anyShort onlyLong noPath base list marked
               baseShort baseDeep listWriter listWriterShort listWriterDeep);
my @trace=qw(reached local parameter static instance field localOrParamOnly argument return oneStep crossEdge);

sub emit {
    print join(',',@_),"\n";
}

sub scores {
    for my $wave (@historical,'twentieth') {
        my $ref=index_by("whole/results/$wave/all-audit.csv",'issue');
        my %d;
        for my $e (rows("whole/results/state-replay/$wave-edits.csv")) {
            die 'distance' unless $e->{receiver}==-1 || $e->{receiver}>0;
            push @{$d{$e->{issue}}},$e->{receiver};
        }
        for my $key (sort grep {m{^$wave/}} keys %$writer) {
            my $r=$writer->{$key};
            my $issue=$r->{issue};
            my $audit=$ref->{$issue};
            my @v=@{delete($d{$issue})//[]};
            my $short=grep {$_>0 && $_<=24} @v;
            my $long=grep {$_>24} @v;
            my $lost=grep {$_==-1} @v;
            die "$key counts" unless $audit && $r->{labels}==@v && $audit->{gold}==@v &&
                $audit->{receiver_targets}==$short && $audit->{deep_receiver_targets}==$short+$long &&
                $r->{touched}==$short+$long && $short+$long+$lost==@v;
            my ($base,$any,$marked)=($r->{registered},$r->{best_seven},int($r->{marked}>0));
            my $v={repo=>$r->{repo}};
            @$v{@metrics}=(scalar @v,$short,$long,$lost,int($short>0),int(!$short && $long>0),int(!$short && !$long),
                $base,$any,$marked, int(!!($base||$short)),int(!!($base||$short||$long)),int(!!($any||$marked)),
                int(!!($any||$marked||$short)),int(!!($any||$marked||$short||$long)));
            die "$key partition" unless $v->{anyShort}+$v->{onlyLong}+$v->{noPath}==1;
            die "$key ceiling" unless $v->{listWriterDeep}==$r->{list_path_bound};
            my $cohort=$wave eq 'twentieth' ? 'twentieth' : 'history';
            push @{$groups{"$cohort,all"}},$v;
            push @{$groups{"$cohort,hard"}},$v if $r->{difficult};
            push @{$groups{"$cohort,separate_hard"}},$v if $r->{difficult} && $r->{separate};
        }
        die "$wave orphan" if keys %d;
    }
    emit(qw(cohort group reports projects need),@metrics);
    for my $group(sort keys %groups) {
        my @v=@{$groups{$group}};
        my %repo=map {$_->{repo}=>1} @v;
        emit($group,scalar @v,scalar keys %repo,int((4*@v+4)/5),
             map {my $k=$_;sum0(map {$_->{$k}} @v)} @metrics);
    }
}

sub channels {
    my %counts;
    for my $wave (@witness) {
        my $old=grep {$_ eq $wave} @historical;
        my $cohort=$old ? '13-16' : '17-20';
        for my $r (rows("results/$wave-flow43-issues.csv")) {
            next unless $r->{mode} eq 'receiver' && $r->{view} eq 'all';
            die 'intake' unless $r->{wave} eq $wave;
            push @{$counts{intake}},$r;
            next unless $r->{difficult};
            my $k="$wave/$r->{issue}";
            my $a=($old ? $writer : $panel)->{$k};
            die "$k panel" unless $a && $a->{difficult} && $a->{labels}==$r->{edits};
            $r->{hit}=$old ? $a->{registered} : $a->{base_hit};
            $r->{fieldRescue}=int(!$r->{hit} && $r->{field}>0);
            $r->{anyRescue}=int(!$r->{hit} && $r->{reached}>0);
            push @{$counts{$cohort}},$r;
            push @{$counts{'13-16-separate'}},$r if $old && $a->{separate};
        }
    }
    emit(qw(cohort unit n mapped),@trace,qw(base fieldRescue anyRescue));
    for my $g(sort keys %counts) {
        my @v=@{$counts{$g}};
        for my $u(qw(targets reports)) {
            my $t=$u eq 'targets';
            my @total;
            for my $k (@trace) {
                push @total,sum0(map {$t?$_->{$k}:int($_->{$k}>0)} @v);
            }
            my @hits=($t || $g eq 'intake') ? ('','','') :
                map {my $k=$_;sum0(map {$_->{$k}} @v)} qw(hit fieldRescue anyRescue);
            emit($g,$u,$t?sum0(map {$_->{edits}} @v):scalar @v,
                sum0(map {$t?$_->{edits}-$_->{unmapped}:int($_->{edits}>$_->{unmapped})} @v),@total,@hits);
        }
    }
}
my $mode=shift//'';
die 'arguments' if @ARGV || $mode!~/^(scores|channels)$/;
$mode eq 'scores' ? scores() : channels();
