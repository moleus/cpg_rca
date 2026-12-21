use strict;
use warnings;
use List::Util qw(sum min);
my $reviews=@ARGV && $ARGV[0] eq '--reviews' ? shift : '';
my $later=@ARGV && $ARGV[0] =~ /\A--(?:tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth)\z/ ? shift : '';
my $wave=$later ? substr($later,2) : 'ninth';
my %counts=(ninth=>215,tenth=>180,eleventh=>313,twelfth=>178,thirteenth=>91,fourteenth=>466,fifteenth=>91,sixteenth=>27,seventeenth=>81,eighteenth=>35);
my %clean_counts=(ninth=>213,tenth=>179,eleventh=>311,twelfth=>175,thirteenth=>89,fourteenth=>459,fifteenth=>91,sixteenth=>27,seventeenth=>80,eighteenth=>34);
my %review_counts=(ninth=>32,tenth=>41,eleventh=>45);
my ($folder,@runs)=@ARGV;
die "expected results folder and optional prior, all, calibration\n" unless $folder;
my %run;
die "unknown or repeated run" if grep { !/^(?:prior|all|calibration)$/ || $run{$_}++ } @runs;
die "prior required for calibration" if $run{calibration} && !$run{prior};
die "$wave intake lacks calibration" if $later && $run{calibration};
sub rows {
    my ($path,$index)=@_;
    open my $h,'<',$path or die "$path $!";
    my $head=<$h> // die "$path empty";
    chomp $head;
    my @cols=split /,/,$head;
    my (%unique,%data);
    die "$path duplicate header" if grep { $unique{$_}++ } @cols;
    while (<$h>) {
        chomp;
        die "$path unexpected quoting" if /"/;
        my @v=split /,/,$_,-1;
        die "$path width" if @v!=@cols;
        my %r;
        @r{@cols}=@v;
        my $key=$index ? join('/',@r{qw(group variant)}) : $r{issue};
        die "bad key $path" if !$key || exists $data{$key};
        $data{$key}=\%r;
    }
    my $expected=$path eq "$wave-reviews.csv" ? $review_counts{$wave} :
        $path eq 'results/project-names.csv'?556:$counts{$wave};
    die "missing cases $path" unless $index || keys(%data)==$expected;
    return \%data;
}
sub numeric {
    my ($r,@cols)=@_;
    for my $c (@cols) {
        die "$r->{issue} expected count $c" unless defined($r->{$c}) && $r->{$c}=~/^\d+$/;
    }
}
sub hit { return $_[0]>0 && $_[0]<=10 ? 1:0 }
my $pairs=rows("results/$wave-pairs.csv");
my $trees=rows("results/$wave-census.csv");
my $overlap=rows("results/$wave-overlap.csv");
my $alignment=rows($later?"$folder/root-counts.csv":'whole/results/ninth/alignment.csv');
my $frames=$later?$alignment:rows('whole/results/ninth/alignment-frames.csv');
my $input=rows("$folder/eligibility.csv");
$review_counts{$wave} //= scalar grep { $_->{primary} } values %$input;
my $annotations=$reviews ? rows("$wave-reviews.csv") : {};
my $names=$reviews ? rows($later?"results/$wave-names.csv":"results/project-names.csv") : {};
my @variants=qw(initialized distance stored supplied constant combined hard);
my @models=qw(initialized shape graph shape_fusion fusion);
my @paths=map { $_.'_targets' } qw(log values receiver wide exact calls backcall bothcall deep_values deep_receiver deep_bothcall raw_exact raw_methods prod_walk);
my @compiler=qw(parsed syntax diagnostics declarations boundMethods nodes edges decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess sourceInvocations siteSource siteOther siteUncertain unvisitedSites);
my @obs=qw(anchors logMethods logs stack frameMethods frameCalls lines);
if ($wave eq 'thirteenth' || $wave eq 'fourteenth' || $wave eq 'fifteenth' || $wave eq 'sixteenth' || $wave eq 'seventeenth' || $wave eq 'eighteenth') {
    push @compiler,qw(unattributedVariable unattributedInitializer fromInitializer fromOuter fromLhs
        rescuedInMethod recoveredNew recoveredInvocation recoveredSource recoveredOther recoveredUncertain stillAttached detached);
    push @obs,qw(logInfoCalls logOwners logWithoutCall);
}
my @labels=qw(target_file declared_targets target_expr ambiguous_targets);
my @ranks=qw(prior added unmatched ambiguous pool mapped store argument literal hard_pool hard_targets);
my @meta=qw(strict frame_gold strict6 clean outside gold methods pool retrieved primary unique initialized old_dropped);
my @stable=(@compiler,@labels,qw(prior added unmatched ambiguous pool mapped initialized digest manifest));
my (%groups,%audits);
for my $tag (@runs) {
    $audits{$tag}=rows("$folder/".($tag eq 'calibration'?'ninth-calibration':"$tag-audit").'.csv');
}
my @header=qw(run group reports projects need java methods gold retrieved old_hits files_mapped declared expr mapped cases_mapped complete with_log with_stack with_frames shifted wrong_line values receiver unlimited calls hard_retained hard_eliminates_hit reachable_cap deep_cap);
push @header, @variants,@models[1..$#models];
for my $k (sort keys %$pairs) {
    my ($p,$t,$o,$v,$f,$e)=map { $_->{$k} } ($pairs,$trees,$overlap,$alignment,$frames,$input);
    for my $r ($t,$o,$v,$f,$e) {
        die "$k identity" unless $r && $r->{repo} eq $p->{repo};
    }
    die "$k revision" unless $t->{parent} eq $p->{parent} && $v->{parent} eq $p->{parent};
    numeric($v,qw(logger stack frames));
    numeric($e,@meta);
    die "$k unknown class" unless $e->{scope}=~/^(?:unmapped|unresolved|logger|same_file|adjacent|remote)$/;
    die "$k label scope" unless (!$e->{gold})==($e->{scope} eq 'unmapped') && (!$e->{strict} || $e->{scope} eq 'remote');
    die "$k invalid flag" if grep { $e->{$_}>1 } qw(strict frame_gold strict6 clean outside primary unique);
    my $clean=!(grep { length $o->{$_} } qw(raw words source));
    my $dupe=grep { length $o->{$_} } qw(within_raw within_words within_source);
    my $strict=$e->{strict} && !$e->{frame_gold};
    my $primary=$clean && $strict;
    die "$k cohort" unless $clean==$e->{clean} && $strict==$e->{strict6} &&
        $primary==$e->{primary} && ($primary && !$dupe)==$e->{unique};
    die "$k retrieval" unless $e->{retrieved}<=min(@$e{qw(gold pool)}) &&
        $e->{initialized}<=$e->{pool} && ($e->{initialized}>0)==($e->{retrieved}>0);
    my @groups=('intake','scope/'.$e->{scope});
    push @groups,'clean' if $clean;
    push @groups,'unique' if $e->{unique};
    if ($primary) {
        push @groups,('primary',$e->{repo});
        push @groups,'outside' if $e->{outside};
        push @groups,($f->{relocated_wrong} ? 'primary_stale' : 'primary_other') unless $later;
        if ($reviews) {
            my $label=delete $annotations->{$k} or die "missing review $k";
            my $r=$names->{$k};
            die "$k names" unless $r && $r->{repo} eq $p->{repo} && $r->{dataset} eq $wave;
            numeric($r,qw(modified stem qualified prefix missing_package));
            die "$k frequency" unless $r->{modified}==$p->{files} && $r->{modified}>=$r->{stem} &&
                $r->{stem}>=$r->{qualified} && $r->{qualified}>=$r->{prefix};
            for my $mode (qw(stem qualified prefix)) {
                push @groups,"review/no_$mode" unless $r->{$mode};
            }
            push @groups,'review/no_stem_outside' if !$r->{stem} && $e->{outside};
            push @groups,'review/'.$label->{hypothesis};
            push @groups,'review/single_target' if $e->{gold}==1;
            push @groups,'review/represented' if $e->{retrieved}>0;
            push @groups,'review/all_retrieved' if $e->{retrieved}==$e->{gold};
            if ($later) {
                my $largest={eighteenth=>'tuscany-sca-2.x',seventeenth=>'carbondata',sixteenth=>'jclouds',fifteenth=>'hop',fourteenth=>'drill',thirteenth=>'jackrabbit-filevault',twelfth=>'phoenix',eleventh=>'qpid-broker-j',tenth=>'falcon'}->{$wave};
                push @groups,'review/other_projects' unless $e->{repo} eq $largest;
                push @groups,'review/clearer_link' unless $label->{hypothesis} eq 'uncertain';
                push @groups,'review/small_patch' if $e->{gold}<=5;
            }
        }
    }
    $groups{$_}{$k}=1 for @groups;
    for my $tag (@runs) {
        my $r=$audits{$tag}{$k};
        die "$k $tag identity" unless $r && $r->{repo} eq $p->{repo};
        if ($tag eq 'calibration') {
            numeric($r,@models,qw(pool mapped));
            for my $c (qw(pool mapped initialized)) {
                die "$k $tag $c" unless $r->{$c}==$audits{prior}{$k}{$c};
            }
            die "$k calibration rank" if grep { $r->{$_}>$r->{pool} || ($r->{$_}>0)!=($r->{mapped}>0) } @models;
            next;
        }
        die "$k incomplete $tag" unless $r->{built} eq '1';
        numeric($r,@compiler,@obs,@labels,@paths,@ranks,@variants);
        for my $c (keys %$e) {
            my $field=$c eq 'pool' ? 'old_pool' : $c eq 'initialized' ? 'old_rank' : $c;
            die "$k $tag failed $field" unless exists $r->{$field} && $r->{$field} eq $e->{$c};
        }
        die "$k $tag census" unless $r->{manifest} eq $t->{java_manifest_sha256} && $r->{parsed}==$t->{regular_java} &&
            $r->{digest}=~/^[0-9a-f]{64}$/ && $r->{version}=~/^[0-9a-f]{64}$/;
        die "$k $tag calls" unless $r->{boundMethods}<=$r->{declarations} &&
            sum(@$r{qw(siteSource siteOther siteUncertain unvisitedSites)})==$r->{sourceInvocations};
        if ($wave eq 'thirteenth' || $wave eq 'fourteenth' || $wave eq 'fifteenth' || $wave eq 'sixteenth' || $wave eq 'seventeenth' || $wave eq 'eighteenth') {
            my $n=sum(@$r{qw(fromInitializer fromOuter fromLhs)});
            die "$k $tag coverage" unless $n==sum(@$r{qw(recoveredNew recoveredInvocation)}) &&
                $n==sum(@$r{qw(recoveredSource recoveredOther recoveredUncertain)}) &&
                $r->{rescuedInMethod}<=$n && $r->{unvisitedSites}==$r->{stillAttached}+$r->{detached};
            die "$k $tag logger" if $r->{logOwners}>$r->{logs} || $r->{logInfoCalls}>$r->{logs};
        }
        die "$k $tag observations" unless $r->{anchors}==($tag eq 'prior'? min(6,$v->{logger}):$v->{logger}) &&
            $r->{stack}==($tag eq 'prior'? min(10,$v->{stack}):$v->{stack}) &&
            $r->{lines}==($tag eq 'prior'?0:$v->{frames});
        die "$k $tag labels" unless $r->{target_file}<=$r->{gold} &&
            $r->{target_expr}<=$r->{declared_targets} &&
            $r->{declared_targets}+$r->{ambiguous_targets}<=$r->{target_file} &&
            $r->{mapped}>=$r->{declared_targets} && $r->{mapped}<=$r->{gold};
        die "$k $tag union" unless $r->{pool}==$r->{declarations}+$r->{unmatched} &&
            $r->{prior}==$e->{pool} && $r->{added}+$r->{prior}<=$r->{pool} &&
            $r->{added}+$r->{prior}+$r->{ambiguous}>=$r->{pool} &&
            $r->{pool}>=$r->{prior} && $r->{store}>=$r->{argument} && $r->{argument}>=$r->{literal};
        die "$k $tag paths" if grep { $r->{$_}>$r->{declared_targets} } @paths;
        for my $c (qw(values_targets receiver_targets bothcall_targets)) {
            die "$k $tag depth $c" if $r->{"deep_$c"}<$r->{$c};
        }
        die "$k $tag hard" unless $r->{hard_pool}<=$r->{prior} && $r->{hard_targets}<=min(@$r{qw(retrieved receiver_targets hard_pool)}) &&
            $r->{hard}<=$r->{hard_pool} && ($r->{hard}>0)==($r->{hard_targets}>0);
        die "$k $tag rank" if grep { $r->{$_}>$r->{pool} || ($r->{$_}>0)!=($r->{mapped}>0) } @variants[0..$#variants-1];
    }
    if ($run{prior} && $run{all}) {
        for my $c (@stable) {
            die "$k graph changed $c" unless $audits{prior}{$k}{$c} eq $audits{all}{$k}{$c};
        }
    }
}
die "overlap population" unless keys(%{$groups{clean}})==$clean_counts{$wave};
die "unmatched reviews" if keys %$annotations;
my %ref_groups=map { $_=>1 } (qw(intake clean primary unique outside),map { $_->{repo} } values %$pairs);
for my $tag (grep { $_ ne 'calibration' } @runs) {
    my $summary=rows("$folder/$tag-summary.csv",1);
    for my $g (sort keys %ref_groups) {
        my @cases=keys %{$groups{$g}};
        my $n=@cases;
        for my $c (@variants) {
            my $s=delete $summary->{"$g/$c"} or die "missing $tag $g $c";
            my ($hits,$gains,$losses)=(0,0,0);
            for my $k (@cases) {
                my $r=$audits{$tag}{$k};
                my ($old,$new)=map { hit($_) } @$r{'initialized',$c};
                $hits+=$new; $gains+=!$old && $new; $losses+=$old && !$new;
            }
            die "$tag $g $c totals" unless join(',',@$s{qw(reports built hits gains losses need)}) eq
                join(',',$n,$n,$hits,$gains,$losses,int((4*$n+4)/5));
        }
    }
    die "unexpected summaries" if keys %$summary;
}
print join(',',@header),"\n";
for my $tag (qw(eligibility),grep { $_ ne 'calibration' } @runs) {
    for my $g (sort keys %groups) {
        next if $reviews && $g !~ m{^review/};
        my @cases=sort keys %{$groups{$g}};
        my $n=@cases;
        my %projects=map { $pairs->{$_}{repo}=>1 } @cases;
        my %v=(run=>$tag,group=>$g,reports=>$n,projects=>scalar(keys %projects),need=>int((4*$n+4)/5));
        for my $k (@cases) {
            my $e=$input->{$k};
            $v{java}+=$trees->{$k}{regular_java};
            $v{gold}+=$e->{gold};
            $v{retrieved}+=$e->{retrieved};
            $v{old_hits}+=hit($e->{initialized});
            $v{with_frames}+=($frames->{$k}{frames}>0);
            unless ($later) {
                $v{shifted}+=($frames->{$k}{shifted}>0);
                $v{wrong_line}+=($frames->{$k}{relocated_wrong}>0);
            }
            next if $tag eq 'eligibility';
            my $r=$audits{$tag}{$k};
            $v{methods}+=$r->{declarations};
            $v{files_mapped}+=$r->{target_file};
            $v{declared}+=$r->{declared_targets};
            $v{expr}+=$r->{target_expr};
            $v{mapped}+=$r->{mapped};
            $v{cases_mapped}+=($r->{mapped}>0);
            $v{complete}+=($r->{mapped}==$r->{gold} && $r->{gold}>0);
            $v{with_log}+=($r->{logMethods}>0);
            $v{with_stack}+=($r->{frameMethods}>0);
            $v{values}+=($r->{values_targets}>0);
            $v{receiver}+=($r->{receiver_targets}>0);
            $v{unlimited}+=($r->{deep_receiver_targets}>0);
            $v{calls}+=($r->{bothcall_targets}>0);
            $v{hard_retained}+=($r->{hard_targets}>0);
            $v{hard_eliminates_hit}+=(hit($r->{initialized}) && !$r->{hard_targets});
            $v{reachable_cap}+=(hit($r->{initialized}) || $r->{receiver_targets}>0);
            $v{deep_cap}+=(hit($r->{initialized}) || $r->{deep_receiver_targets}>0);
            $v{$_}+=hit($r->{$_}) for @variants;
            if ($tag eq 'prior' && $run{calibration}) {
                $v{$_}+=hit($audits{calibration}{$k}{$_}) for @models[1..$#models];
            }
        }
        print join(',',map { $v{$_}//'' } @header),"\n";
    }
}
